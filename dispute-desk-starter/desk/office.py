"""Everything around the graph: new disputes, answers from people, reminders, and work that a crash interrupted."""
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from .gateway import FakeStripe, RealStripe, now
from .graph import build

HERE = Path(__file__).resolve().parent.parent
REMIND_DAYS = (5, 2, 1)


class Office:
    def __init__(self, folder: Path, stripe=None, orders: Path | None = None):
        folder.mkdir(parents=True, exist_ok=True); self.folder = folder; orders = orders or HERE / "samples" / "orders.json"
        key = os.environ.get("STRIPE_SECRET_KEY")
        self.stripe = stripe or (RealStripe(key) if key else FakeStripe(folder / "fake-stripe.db"))
        self.saved = SqliteSaver(sqlite3.connect(folder / "waiting.db", check_same_thread=False, timeout=10))
        self.graph = build(self.stripe, json.loads(orders.read_text(encoding="utf-8")), orders.parent, self.saved)
        self.db = sqlite3.connect(folder / "office.db", isolation_level=None, check_same_thread=False, timeout=10)
        self.db.execute("create table if not exists opened (dispute text primary key, at integer)")
        self.db.execute("create table if not exists reminder (dispute text, days integer, primary key (dispute, days))")
        self.db.execute("create table if not exists log (at integer, dispute text, who text, what text, seal text)")

    @contextmanager
    def alone(self):
        """One process at a time, so that two people who press Yes at once cannot both go through. A crash frees it."""
        lock = sqlite3.connect(self.folder / "lock.db", isolation_level=None, timeout=20, check_same_thread=False)
        lock.execute("begin exclusive")
        try:
            yield
        finally:
            lock.close()

    @staticmethod
    def _thread(dispute_id: str) -> dict:
        return {"configurable": {"thread_id": dispute_id}}

    def _run(self, dispute_id: str, go) -> None:
        self.graph.invoke(go, self._thread(dispute_id), durability="sync")  # save each step before the next one starts

    def open(self, dispute_id: str) -> bool:
        """A new dispute. Stripe may send the same message twice, and that is fine."""
        with self.alone():
            if not self.db.execute("insert or ignore into opened values (?, ?)", (dispute_id, now())).rowcount:
                return False
            self._run(dispute_id, {"dispute_id": dispute_id}); return True

    def waiting(self, dispute_id: str) -> dict | None:
        """What a person has to look at, or None."""
        asked = self.graph.get_state(self._thread(dispute_id)).interrupts
        return asked[0].value if asked else None

    def result(self, dispute_id: str) -> str | None:
        return None if self.waiting(dispute_id) else self.graph.get_state(self._thread(dispute_id)).values.get("result")

    # [guide:decide]
    def decide(self, dispute_id: str, say: str, seal: str, who: str, note: str = "") -> str:
        with self.alone():
            view = self.waiting(dispute_id)
            if view is None:
                return self.result(dispute_id) or "not_waiting"
            if view["seal"] != seal:
                return "look_again"  # the page was open while the file changed
            self.db.execute("insert into log values (?, ?, ?, ?, ?)", (now(), dispute_id, who, say, seal))
            self._run(dispute_id, Command(resume={"say": say, "seal": seal, "who": who, "note": note}))
            return "waiting" if self.waiting(dispute_id) else self.result(dispute_id)
    # [/guide:decide]

    # [guide:tick]
    def tick(self, tell=print) -> None:
        """Run this every hour. A paused graph does not watch the clock, and does not wake up by itself."""
        for (dispute_id,) in self.db.execute("select dispute from opened order by at").fetchall():
            try:
                with self.alone():
                    state = self.graph.get_state(self._thread(dispute_id))
                    if not state.values:
                        self._run(dispute_id, {"dispute_id": dispute_id})  # it stopped before the first step was saved
                    elif state.next and not state.interrupts:
                        self._run(dispute_id, None)  # a crash stopped it halfway: go on from the last saved step
            except Exception as e:  # one broken file must not silence the reminders for the others
                tell(f"{dispute_id}: needs a look. {type(e).__name__}: {e}"); continue
            if view := self.waiting(dispute_id):
                left = (view["facts"]["due_by"] - now()) / 86400
                due = [d for d in REMIND_DAYS if left <= d]
                if left <= 0:
                    due = [0]
                if due and self.db.execute("insert or ignore into reminder values (?, ?)", (dispute_id, due[-1])).rowcount:
                    f = view["facts"]
                    tell(f"{dispute_id}: {f['amount']}, no decision. " + (f"Answer before {f['due']}. {left:.1f} days left." if left > 0 else "The deadline has passed. The money stays with the customer."))
    # [/guide:tick]
