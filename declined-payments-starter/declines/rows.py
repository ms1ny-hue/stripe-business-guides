"""Turns a Stripe charge into one small record. One record is one attempt to pay."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

CODES = {c["code"]: c for c in json.loads((Path(__file__).parent / "codes.json").read_text())["codes"]}


# [guide:record]
def from_charge(charge: dict) -> dict:
    """The facts that explain a refusal. No card number, no address, no phone, no IP."""
    outcome = charge.get("outcome") or {}
    card = (charge.get("payment_method_details") or {}).get("card") or {}
    who = charge.get("billing_details") or {}
    failed = charge["status"] == "failed"
    reason = (outcome.get("reason") or charge.get("failure_code") or "no_reason_given") if failed else ""
    return {
        "id": charge["id"],
        "at": charge["created"],
        "status": charge["status"],
        "cents": charge["amount"],
        "currency": charge["currency"],
        "reason": reason,
        "group": group_of(reason) if failed else "",
        "advice": outcome.get("advice_code") or "",
        "blocked": outcome.get("type") == "blocked",  # stopped by Stripe, never sent to the bank
        "kind": kind_of(charge),
        "country": card.get("country") or "",
        "brand": card.get("brand") or "",
        "form": "wallet" if card.get("wallet") else (charge.get("metadata") or {}).get("form", ""),
        "last4": card.get("last4") or "",
        "exp": f"{card['exp_month']:02d}/{card['exp_year'] % 100:02d}" if card.get("exp_month") else "",
        "card": card.get("fingerprint") or "",
        "name": who.get("name") or "",
        "email": (who.get("email") or charge.get("receipt_email") or "").lower(),
        "item": charge.get("description") or "",
    }
# [/guide:record]


def group_of(reason: str) -> str:
    """later, ask, stop or you. A code that we do not know goes to "ask": a person should look."""
    return CODES.get(reason, {}).get("lane", "ask")


def kind_of(charge: dict) -> str:
    """Was the customer there (order), or did your system charge a saved card (renewal)?

    Stripe does not write this on the charge in one simple field. Put metadata["kind"] on the payment when you
    create it. Without it we guess from the description, and a guess can be wrong.
    """
    kind = (charge.get("metadata") or {}).get("kind")
    return kind if kind in ("order", "renewal") else "renewal" if (charge.get("description") or "").startswith("Subscription update") else "order"


def to_charge(row: dict) -> dict:
    """A sample row, dressed as the charge that Stripe would send. Only for the demo and the tests."""
    month, year = row["exp"].split("/")
    failed = row["status"] == "failed"
    return {
        "id": "ch_" + row["id"], "object": "charge", "livemode": False, "created": row["at"], "status": row["status"], "amount": row["cents"], "currency": "usd",
        "description": row["item"], "metadata": {"kind": row["kind"], "form": row["form"]}, "failure_code": "card_declined" if failed else None,
        "billing_details": {"name": row["name"], "email": row["email"], "phone": "555-0100", "address": {"line1": "1 Example Street"}},
        "outcome": {"type": "issuer_declined" if failed else "authorized", "network_status": "declined_by_network" if failed else "approved_by_network", "reason": row["reason"] or None},
        "payment_method_details": {"type": "card", "card": {"brand": row["brand"], "country": row["country"], "last4": row["last4"], "exp_month": int(month), "exp_year": 2000 + int(year), "fingerprint": row["card"], "wallet": {"type": "apple_pay"} if row["form"] == "wallet" else None}},
    }


def day(at: float) -> str:
    return datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%d")
