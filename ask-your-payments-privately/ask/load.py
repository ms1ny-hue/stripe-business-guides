"""Reads payments and open invoices from CSV files. Amounts become whole cents, so that sums are exact."""
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

# Column names differ between exports. The first name that is in the file wins.
NAMES = {
    "id": ["id"],
    "day": ["Created date (UTC)", "Created (UTC)", "Created"],
    "amount": ["Amount"],
    "refunded": ["Amount Refunded", "Refunded Amount"],
    "refund_day": ["Refunded date (UTC)"],
    "currency": ["Currency"],
    "status": ["Status"],
    "reason": ["Decline Reason", "Failure Code"],
    "name": ["Customer Name", "Card Name"],
    "email": ["Customer Email"],
    "due": ["Due Date (UTC)", "Due Date"],
    "amount_due": ["Amount Due"],
}


@dataclass(frozen=True)
class Payment:
    id: str
    day: date
    cents: int
    refunded: int
    refund_day: date | None
    ok: bool
    reason: str
    name: str
    email: str


@dataclass(frozen=True)
class Invoice:
    id: str
    name: str
    email: str
    cents: int
    due: date


def cents(text: str) -> int:
    try:
        value = Decimal(text.replace(",", "").replace("$", "").strip() or "0")
    except InvalidOperation:
        raise ValueError(f"Not an amount: {text!r}") from None
    if value != value.quantize(Decimal("0.01")):
        raise ValueError(f"More than two decimals: {text!r}")
    return int(value * 100)


def _rows(path, needed):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        found = {k: next((n for n in names if n in (reader.fieldnames or [])), None) for k, names in NAMES.items()}
        missing = [NAMES[k][0] for k in needed if not found[k]]
        if missing:
            raise ValueError(f"{Path(path).name} has no column {', '.join(missing)}")
        for row in reader:
            yield {k: (row[c] or "").strip() if c else "" for k, c in found.items()}


def day(text: str) -> date:
    return date.fromisoformat(text[:10])


def payments(path) -> list[Payment]:
    out = []
    for r in _rows(path, ["id", "day", "amount", "status", "name"]):
        if r["currency"].lower() not in ("", "usd"):
            raise ValueError("This sample adds up US dollars only. Split the file by currency first.")
        out.append(Payment(r["id"], day(r["day"]), cents(r["amount"]), cents(r["refunded"]), day(r["refund_day"]) if r["refund_day"] else None, r["status"].lower() in ("paid", "succeeded", "refunded", "partial refund"), r["reason"], r["name"], r["email"].lower()))
    return out


def invoices(path) -> list[Invoice]:
    return [Invoice(r["id"], r["name"], r["email"].lower(), cents(r["amount_due"]), day(r["due"])) for r in _rows(path, ["id", "name", "amount_due", "due"])]
