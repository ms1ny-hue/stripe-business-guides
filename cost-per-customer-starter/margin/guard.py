"""The limit check before each AI call. It uses its own small database, so it still works when Langfuse is down or late."""
import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

SCHEMA = """
create table if not exists call (
  id text primary key, customer text not null, month text not null, day text not null, model text not null,
  reserved integer not null, cost integer, answered integer not null default 0, started integer not null
);
create index if not exists call_customer on call (customer, month);
create table if not exists sent (
  identifier text primary key, customer text not null, day text not null, value integer not null,
  state text not null check (state in ('sending', 'sent')), at integer not null
);
"""


@dataclass(frozen=True)
class Decision:
    kind: str  # "ok", "small" (use the cheaper AI) or "stop"
    call_id: str | None
    left: int  # micros left this month, before this call


class Guard:
    def __init__(self, path: str = "margin.db", *, limit: int = 30_000_000, small_from_pct: int = 80, limits: dict | None = None):
        self.path, self.limit, self.small_from_pct, self.limits = str(path), limit, small_from_pct, limits or {}
        with self.db() as db:
            db.execute("pragma journal_mode = wal")
            db.executescript(SCHEMA)

    def db(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10, isolation_level=None, factory=_Closing)

    # [guide:guard]
    def reserve(self, customer: str, large: tuple, small: tuple, now: float | None = None) -> Decision:
        """large and small are (model, the most this call can cost). Ask before the call, not after it."""
        moment = datetime.fromtimestamp(now or time.time(), UTC)
        month, day, limit = f"{moment:%Y-%m}", f"{moment:%Y-%m-%d}", self.limits.get(customer, self.limit)
        with self.db() as db:
            db.execute("begin immediate")  # two calls at the same moment take turns here
            total = "select coalesce(sum(coalesce(cost, reserved)), 0) from call where customer = ? and month = ?"
            used = db.execute(total, (customer, month)).fetchone()[0]
            kind, (model, most) = "ok", large
            if used * 100 >= limit * self.small_from_pct or used + most > limit:
                kind, (model, most) = "small", small
            if used + most > limit:
                db.execute("rollback")
                return Decision("stop", None, limit - used)
            call_id = uuid.uuid4().hex
            row = (call_id, customer, month, day, model, most, int(moment.timestamp()))
            db.execute("insert into call values (?, ?, ?, ?, ?, ?, null, 0, ?)", row)
            db.execute("commit")
        return Decision(kind, call_id, limit - used)

    def settle(self, call_id: str, cost: int) -> None:
        """The answer is there: swap the reserved amount for the real one."""
        with self.db() as db:
            db.execute("update call set cost = ?, answered = 1 where id = ?", (cost, call_id))
    # [/guide:guard]

    def failed(self, call_id: str, cost: int = 0) -> None:
        """No answer came. Nothing to bill. If the AI company still charges you, pass the cost."""
        with self.db() as db:
            db.execute("update call set cost = ?, answered = 0 where id = ?", (cost, call_id))

    def by_customer(self, month: str) -> dict[str, int]:
        """What our own records say. The nightly job holds this against Langfuse."""
        with self.db() as db:
            return dict(db.execute("select customer, sum(coalesce(cost, reserved)) from call where month = ? group by customer", (month,)))

    def answers_on(self, day: str) -> dict[str, int]:
        with self.db() as db:
            return dict(db.execute("select customer, count(*) from call where day = ? and answered = 1 group by customer", (day,)))


class _Closing(sqlite3.Connection):
    """'with' on a plain sqlite3 connection does not close it. This one does."""

    def __exit__(self, *exc):
        try:
            if self.in_transaction:
                self.execute("rollback")
        finally:
            self.close()
        return False
