"""The four things that the desk does at Stripe. FakeStripe is a stand-in on disk. RealStripe talks to your Stripe sandbox."""
import json
import os
import sqlite3
import time
from pathlib import Path

OPEN = ("needs_response", "warning_needs_response")  # "warning_" means an inquiry: a question from the bank, not yet a dispute


def now() -> int:
    """Seconds since 1970. DESK_NOW moves the clock in tests and in the demo."""
    return int(os.environ.get("DESK_NOW") or time.time())


class RealStripe:
    def __init__(self, key: str, **options):
        if not key.startswith(("sk_test_", "rk_test_")):
            raise SystemExit("This is practice code. It takes only a Stripe sandbox key that starts with sk_test_ or rk_test_.")
        import stripe
        self.client = stripe.StripeClient(key, **options)

    def get(self, dispute_id: str) -> dict:
        d = self.client.v1.disputes.retrieve(dispute_id)
        return {"id": d.id, "charge": d.charge if isinstance(d.charge, str) else d.charge.id, "amount": d.amount, "currency": d.currency, "reason": d.reason, "status": d.status,
                "due_by": d.evidence_details.due_by, "answers": d.evidence_details.submission_count, "seal": (d.metadata.to_dict() if d.metadata else {}).get("desk_seal")}

    def upload(self, path: Path) -> str:
        with open(path, "rb") as f:
            return self.client.v1.files.create({"purpose": "dispute_evidence", "file": f}).id

    def answer(self, dispute_id: str, evidence: dict, seal: str) -> None:
        self.client.v1.disputes.update(dispute_id, {"evidence": evidence, "metadata": {"desk_seal": seal}, "submit": True}, {"idempotency_key": f"answer-{dispute_id}-{seal}"})

    def close(self, dispute_id: str) -> None:
        self.client.v1.disputes.close(dispute_id, options={"idempotency_key": f"close-{dispute_id}"})


class FakeStripe:
    """Follows the documented behavior that matters here: one answer per dispute, none after the deadline, repeated keys do nothing new."""

    def __init__(self, path: Path):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10, check_same_thread=False)
        self.db.execute("create table if not exists dispute (id text primary key, data text)")
        self.db.execute("create table if not exists call (n integer primary key, what text, dispute text, key text unique, body text)")

    def open_dispute(self, dispute_id: str, charge: str, amount: int, reason: str, days: float = 9, status: str = "needs_response") -> dict:
        d = {"id": dispute_id, "charge": charge, "amount": amount, "currency": "usd", "reason": reason, "status": status, "due_by": now() + int(days * 86400), "answers": 0, "seal": None}
        self.save(d); return d

    def save(self, d: dict) -> None:
        self.db.execute("insert or replace into dispute values (?, ?)", (d["id"], json.dumps(d)))

    def get(self, dispute_id: str) -> dict:
        return json.loads(self.db.execute("select data from dispute where id = ?", (dispute_id,)).fetchone()[0])

    def calls(self, what: str) -> list:
        return self.db.execute("select dispute, body from call where what = ?", (what,)).fetchall()

    def upload(self, path: Path) -> str:
        return f"file_sample_{path.stem}"

    def _once(self, what: str, dispute_id: str, key: str, body: str) -> dict | None:
        if self.db.execute("select 1 from call where key = ?", (key,)).fetchone():
            return None  # the same key again: Stripe repeats the first answer and does nothing new
        d = self.get(dispute_id)
        if d["status"] not in OPEN or d["answers"] or now() >= d["due_by"]:
            raise RuntimeError(f"Stripe refuses: {dispute_id} is {d['status']}, answers sent: {d['answers']}")
        self.db.execute("insert into call (what, dispute, key, body) values (?, ?, ?, ?)", (what, dispute_id, key, body)); return d

    def answer(self, dispute_id: str, evidence: dict, seal: str) -> None:
        if d := self._once("answer", dispute_id, f"answer-{dispute_id}-{seal}", json.dumps(evidence)):
            self.save(d | {"answers": 1, "seal": seal, "status": "warning_under_review" if d["status"].startswith("warning") else "under_review"})

    def close(self, dispute_id: str) -> None:
        if d := self._once("close", dispute_id, f"close-{dispute_id}", ""):
            self.save(d | {"status": "lost"})
