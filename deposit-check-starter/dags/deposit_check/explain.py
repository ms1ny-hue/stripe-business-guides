"""Takes one deposit apart. All money is whole cents, so nothing is ever rounded twice."""

GROUPS = {
    "charge": "sales",
    "refund": "refunds", "refund_failure": "refunds", "partial_capture_reversal": "refunds",
    "dispute": "disputes", "dispute_reversal": "disputes",
    "fee": "other_fees", "network_cost": "other_fees", "tax": "other_fees",
    "risk_reserved_funds": "held", "connect_reserved_funds": "held",
}


NO_CENTS = {"bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf", "ugx", "vnd", "vuv", "xaf", "xof", "xpf"}


# [guide:explain]
def explain(payout, lines):
    """Every cent of the payout goes to one named group. What we do not know keeps its own name."""
    out = {"sales": 0, "card_fees": 0, "refunds": 0, "disputes": 0, "dispute_fees": 0, "other_fees": 0, "held": 0}
    counts, other, problems = {}, {}, []
    if payout["currency"] in NO_CENTS:
        raise ValueError(f"This starter writes amounts with cents. {payout['currency'].upper()} has none.")
    for line in lines:
        kind = line["reporting_category"]
        if kind == "payout":
            continue  # Stripe lists the payout among its own lines. Counting it would hide everything.
        if line["currency"] != payout["currency"]:
            problems.append(f"{line['id']} is in {line['currency']}, the payout is in {payout['currency']}")
            continue
        if line["amount"] - line["fee"] != line["net"]:
            problems.append(f"{line['id']}: amount minus fee is not the net")
        group = GROUPS.get(kind)
        counts[group or kind] = counts.get(group or kind, 0) + 1
        if group is None:
            other[kind] = other.get(kind, 0) + line["net"]
        elif group in ("other_fees", "held"):
            out[group] += line["net"]
        else:
            out[group] += line["amount"]
            out["dispute_fees" if group == "disputes" else "card_fees"] -= line["fee"]
    explained = sum(out.values()) + sum(other.values())
    return {**out, "other": other, "counts": counts, "explained": explained,
            "unexplained": payout["amount"] - explained, "problems": problems}
# [/guide:explain]


def dollars(cents, currency="usd"):
    sign = "-" if cents < 0 else ""
    mark = "$" if currency == "usd" else f"{currency.upper()} "
    return f"{sign}{mark}{abs(cents) // 100:,}.{abs(cents) % 100:02}"


def in_words(payout, e):
    names = [("sales", "Sales"), ("card_fees", "Card fees"), ("refunds", "Refunds"), ("disputes", "Disputed payments"),
             ("dispute_fees", "Dispute fees"), ("other_fees", "Other Stripe fees"), ("held", "Held back or released")]
    rows = [(text, e[key]) for key, text in names if e[key]] + sorted(e["other"].items())
    return "\n".join([f"Deposit {payout['id']}, expected {payout['arrival']}: {dollars(payout['amount'])}",
                      *[f"  {text:<24}{dollars(value):>12}" for text, value in rows],
                      f"  {'Not explained':<24}{dollars(e['unexplained']):>12}"])
