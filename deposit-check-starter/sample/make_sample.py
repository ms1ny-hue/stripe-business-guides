"""Makes the sample data: a made-up bicycle shop, three weekly payouts, one bank file, one order list.

The page, the tests and the Airflow job all read these files. Run: python sample/make_sample.py
"""
import csv
import json
from datetime import UTC, date, datetime
from pathlib import Path

HERE = Path(__file__).parent
SALES = {  # day in December 2026: dollars of each sale
    4: [64, 210, 38.5], 5: [145, 89, 420, 27], 6: [52, 118],
    7: [95, 340, 61.5], 8: [48, 186, 230], 9: [75, 560, 33], 10: [129, 88, 415],
    11: [72, 254, 96], 12: [310, 44, 175, 67.5], 13: [139, 58],
    14: [81, 149], 15: [36.5, 275], 16: [99, 62, 118], 17: [450, 23],
}
NOT_PAID = (8, 186)  # the card was declined, and the shop's order list says "paid" anyway
ITEMS = ["Helmet", "City tires", "Bell", "Tune-up", "Lights", "Child seat", "Lock", "Brake job", "Pump", "Wheel", "Saddle", "Gloves"]


def cents(dollars):
    return round(dollars * 100)


def card_fee(amount):  # 2.9% + 30 cents, Stripe's listed US price for domestic cards
    return (amount * 29 + 500) // 1000 + 30


def stamp(day, hour, minute=5):
    return int(datetime(2026, 12, day, hour, minute, tzinfo=UTC).timestamp())


def available(day):
    """Two business days later. A weekend sale counts as Monday's."""
    weekday = date(2026, 12, day).weekday()
    return stamp(day + {3: 4, 4: 4, 5: 4, 6: 3}.get(weekday, 2), 0, 0)


def line(n, kind, category, amount, fee, source, text, created, available):
    return {"id": f"txn_sample_{n:03}", "type": kind, "reporting_category": category, "amount": amount, "fee": fee,
            "net": amount - fee, "currency": "usd", "source": source, "description": text, "created": created, "available_on": available}


orders, by_payout, number, n = [], {7: [], 14: [], 21: []}, 1033, 0
for day, sales in SALES.items():
    payout = 14 if day <= 10 else 21  # paid out on the Monday after the money becomes available
    for i, dollars in enumerate(sales):
        amount, n = cents(dollars), n + 1
        failed = (day, dollars) == NOT_PAID
        charge = f"ch_sample_{number}"
        orders.append({"order": f"#{number}", "date": f"2026-12-{day:02}", "amount": f"{amount / 100:.2f}", "status": "paid", "payment_id": "" if failed else charge})
        if not failed:
            by_payout[payout].append(line(n, "charge", "charge", amount, card_fee(amount), charge, f"Order #{number} {ITEMS[number % 12]}", stamp(day, 14 + i), available(day)))
        number += 1
by_payout[7].append(line(900, "charge", "charge", 51000, card_fee(51000), "ch_sample_1031", "Order #1031 Used bike", stamp(2, 15), available(2)))
by_payout[7].append(line(901, "charge", "charge", 7400, card_fee(7400), "ch_sample_1032", "Order #1032 Lights", stamp(3, 16), available(3)))
by_payout[14] += [
    line(902, "refund", "refund", -8900, 0, "re_sample_1", "Refund for order #1037", stamp(9, 11), stamp(9, 11)),
    line(903, "refund", "refund", -4000, 0, "re_sample_2", "Part refund for order #1043", stamp(10, 12), stamp(10, 12)),
    line(904, "adjustment", "dispute", -16500, 1500, "du_sample_1", "Dispute for order #988", stamp(10, 9), stamp(10, 9)),
]

payouts = []
for day, status, trace in [(7, "paid", "TRACE0007"), (14, "paid", "TRACE0014"), (21, "paid", "TRACE0021")]:
    lines = by_payout[day]
    amount = sum(x["net"] for x in lines)
    payouts.append({"id": f"po_sample_{day}", "amount": amount, "currency": "usd", "automatic": True, "status": status,
                    "reconciliation_status": "completed", "arrival_date": stamp(day, 0, 0), "trace_id": {"status": "supported", "value": trace}})
    # Stripe lists the payout itself among its own transactions. Counting it would make every total zero.
    lines.append(line(910 + day, "payout", "payout", -amount, 0, f"po_sample_{day}", "STRIPE PAYOUT", stamp(day, 0, 0), stamp(day, 0, 0)))

(HERE / "stripe.json").write_text(json.dumps({"payouts": payouts, "lines": {f"po_sample_{d}": x for d, x in by_payout.items()}}, indent=1) + "\n")


def write(name, head, rows):
    with open(HERE / name, "w", newline="") as f:
        w = csv.DictWriter(f, head, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


write("orders.csv", ["order", "date", "amount", "status", "payment_id"], orders)
money = {p["id"]: f"{p['amount'] / 100:.2f}" for p in payouts}
write("bank.csv", ["date", "description", "amount", "reference"], [
    {"date": "2026-12-07", "description": "STRIPE TRANSFER JUNIPER CYCLES", "amount": money["po_sample_7"], "reference": "TRACE0007"},
    {"date": "2026-12-09", "description": "RENT DECEMBER", "amount": "-2400.00", "reference": ""},
    {"date": "2026-12-15", "description": "STRIPE TRANSFER JUNIPER CYCLES", "amount": money["po_sample_14"], "reference": ""},
    {"date": "2026-12-16", "description": "CASH DEPOSIT", "amount": "380.00", "reference": ""},
])  # the third payout never shows up in this bank file


def when(seconds):
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%d %H:%M:%S")


write("payout-report.csv", ["automatic_payout_effective_at", "automatic_payout_id", "available_on", "balance_transaction_id", "created", "currency", "description", "fee", "gross", "net", "reporting_category"], [
    {"automatic_payout_effective_at": when(stamp(14, 0, 0)), "automatic_payout_id": "po_sample_14", "available_on": when(x["available_on"]), "balance_transaction_id": x["id"], "created": when(x["created"]),
     "currency": "usd", "description": x["description"], "fee": f"{x['fee'] / 100:.2f}", "gross": f"{x['amount'] / 100:.2f}", "net": f"{x['net'] / 100:.2f}", "reporting_category": x["reporting_category"]}
    for x in by_payout[14] if x["reporting_category"] != "payout"])
