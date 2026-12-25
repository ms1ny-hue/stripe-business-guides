"""The order book: one row per paid checkout, and it never forgets one.

SQLite keeps this example free of set-up. It fits one server. With more than one, use the same
two ideas in PostgreSQL: a unique session id, and a claim that only one worker can win.
"""
import sqlite3
import threading
import time

SCHEMA = """
create table if not exists orders (
  session_id text primary key,              -- one row per checkout, however often we hear about it
  state      text not null default 'to_do', -- to_do, waiting, delivered, not_paid, refunded, needs_a_person
  tries      integer not null default 0,
  due_at     real not null,
  heard_from text not null,                 -- message, thank_you_page or nightly_check
  noted_at   real not null,
  done_at    real,
  last_error text
);
create index if not exists orders_due on orders (state, due_at);
"""


def open_book(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("pragma journal_mode = wal")
    db.execute("pragma synchronous = full")  # a note survives a power cut, not only a crash
    db.executescript(SCHEMA)
    return db


_mine = threading.local()


def my_book(path: str) -> sqlite3.Connection:
    """One connection per thread. FastAPI answers from many threads, and they must not share one."""
    if not hasattr(_mine, "db"):
        _mine.db = open_book(path)
    return _mine.db


# [guide:note]
def note(db, session_id: str, heard_from: str) -> bool:
    """Write the order down. Hearing about it again changes nothing, except that a waiting order is looked at now."""
    now = time.time()
    new = db.execute(
        "insert into orders (session_id, due_at, heard_from, noted_at) values (?, ?, ?, ?) "
        "on conflict (session_id) do nothing",
        (session_id, now, heard_from, now),
    ).rowcount
    if not new:
        db.execute("update orders set due_at = ? where session_id = ? and state = 'waiting'", (now, session_id))
    return bool(new)
# [/guide:note]


# [guide:claim]
def claim(db, lease_seconds: float):
    """Take one order that is due. If this worker dies, the order is due again when the lease ends."""
    now = time.time()
    return db.execute(
        "update orders set tries = tries + 1, due_at = ? where session_id = ("
        "  select session_id from orders where state in ('to_do', 'waiting') and due_at <= ?"
        "  order by due_at limit 1) returning *",
        (now + lease_seconds, now),
    ).fetchone()
# [/guide:claim]


def finish(db, session_id: str, state: str) -> None:
    db.execute("update orders set state = ?, done_at = ?, last_error = null where session_id = ?", (state, time.time(), session_id))


def later(db, session_id: str, state: str, wait: float, why: str) -> None:
    db.execute("update orders set state = ?, due_at = ?, last_error = ? where session_id = ?", (state, time.time() + wait, why[:300], session_id))


def state_of(db, session_id: str) -> str | None:
    row = db.execute("select state from orders where session_id = ?", (session_id,)).fetchone()
    return row["state"] if row else None


def late(db, minutes: float = 10) -> list[sqlite3.Row]:
    """Orders that a person should look at: stuck, or open for too long."""
    return db.execute(
        "select * from orders where state = 'needs_a_person' or (state = 'to_do' and noted_at < ?)"
        " or (state = 'waiting' and noted_at < ?) order by noted_at",
        (time.time() - minutes * 60, time.time() - 15 * 86400),
    ).fetchall()
