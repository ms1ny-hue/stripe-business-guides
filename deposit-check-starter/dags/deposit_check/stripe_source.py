"""Where payouts come from: the sample file, or a Stripe sandbox. Both answer the same three questions."""
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path


def _day(seconds):
    return datetime.fromtimestamp(seconds, UTC).date()


def _payout(p):
    trace = p.get("trace_id") or {}
    return {"id": p["id"], "amount": p["amount"], "currency": p["currency"], "status": p["status"], "automatic": p["automatic"],
            "ready": p["reconciliation_status"], "arrival": _day(p["arrival_date"]).isoformat(), "trace_id": trace.get("value")}


KEEP = ("id", "reporting_category", "amount", "fee", "net", "currency", "source", "description", "created")


class SampleStripe:
    """A stand-in. It reads sample/stripe.json and never uses the network."""

    def __init__(self, path):
        self.data = json.loads(Path(path).read_text())

    def payouts(self, first, last):
        return [p for p in map(_payout, self.data["payouts"]) if first.isoformat() <= p["arrival"] <= last.isoformat()]

    def payout(self, payout_id):
        return next(_payout(p) for p in self.data["payouts"] if p["id"] == payout_id)

    def lines(self, payout_id):
        return [{k: line[k] for k in KEEP} for line in self.data["lines"][payout_id]]


class SandboxStripe:
    """Reads a Stripe sandbox with the official library. It only ever reads."""

    def __init__(self, key, client=None):
        if not key.startswith(("sk_test_", "rk_test_")):
            raise ValueError("Use a sandbox key (sk_test_ or rk_test_). This starter refuses live keys.")
        if client is None:
            from stripe import StripeClient
            client = StripeClient(key, max_network_retries=2)
        self.client = client

    # [guide:stripe]
    def payouts(self, first, last):
        start = datetime(first.year, first.month, first.day, tzinfo=UTC)
        end = datetime(last.year, last.month, last.day, tzinfo=UTC) + timedelta(days=1)
        found = self.client.v1.payouts.list({"arrival_date": {"gte": int(start.timestamp()), "lt": int(end.timestamp())}, "limit": 100})
        return [_payout(p.to_dict()) for p in found.auto_paging_iter()]

    def lines(self, payout_id):
        found = self.client.v1.balance_transactions.list({"payout": payout_id, "limit": 100})
        return [{k: line.to_dict().get(k) for k in KEEP} for line in found.auto_paging_iter()]
    # [/guide:stripe]

    def payout(self, payout_id):
        return _payout(self.client.v1.payouts.retrieve(payout_id).to_dict())


def source_from_env(sample):
    key = os.environ.get("STRIPE_API_KEY", "").strip()
    return SandboxStripe(key) if key else SampleStripe(sample)
