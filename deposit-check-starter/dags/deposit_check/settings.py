"""Reads the few settings from the environment. Without any, the job runs on the sample files."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "sample"


def path(name, default):
    return Path(os.environ.get(name) or default)


def files():
    out = path("DEPOSIT_CHECK_DATA", ROOT / "data")
    out.mkdir(parents=True, exist_ok=True)
    return {"stripe": SAMPLE / "stripe.json", "bank": path("BANK_FILE", SAMPLE / "bank.csv"), "orders": path("ORDERS_FILE", SAMPLE / "orders.csv"),
            "ledger": out / "ledger.db", "alerts": out / "alerts.txt"}


def uses_sample():
    return not os.environ.get("STRIPE_API_KEY", "").strip()
