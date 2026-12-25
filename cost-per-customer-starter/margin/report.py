"""Puts the two lists next to each other. The web page of the guide uses the same rules (data/cases.json tests both)."""
import csv
from dataclasses import dataclass

from .langfuse_costs import Costs
from .money import MICROS_PER_CENT, show
from .stripe_money import Money

NEXT = {
    "loses": "Costs more than they pay. Find out what they do, then talk.",
    "no_payment": "Uses AI, no payment. A trial, a failed payment or a wrong ID?",
    "watch": "Close to the line. Look again next month.",
    "fine": "",
    "unused": "Pays, does not use the AI.",
}


# [guide:flag]
def flag(received: int, cost: int, watch_pct: int = 50) -> str:
    """received in cents, cost in millionths of a dollar."""
    if cost <= 0:
        return "unused" if received > 0 else "none"
    if received <= 0:
        return "no_payment"
    if cost > received * MICROS_PER_CENT:
        return "loses"
    if cost * 100 >= received * MICROS_PER_CENT * watch_pct:
        return "watch"
    return "fine"
# [/guide:flag]


@dataclass(frozen=True)
class Row:
    customer: str
    received: int
    cost: int
    flag: str

    @property
    def left(self) -> float:
        return self.received - self.cost / MICROS_PER_CENT


def compare(costs: Costs, money: Money, watch_pct: int = 50) -> list[Row]:
    ids = set(costs.by_customer) | set(money.by_customer)
    rows = [Row(i, money.by_customer.get(i, 0), costs.by_customer.get(i, 0), flag(money.by_customer.get(i, 0), costs.by_customer.get(i, 0), watch_pct)) for i in ids]
    return sorted(rows, key=lambda r: (r.left, r.customer))


def problems(costs: Costs, money: Money, own: dict[str, int] | None = None, slack_pct: int = 2) -> list[str]:
    """Reasons not to trust the list yet. An empty list is the good case."""
    found = []
    if costs.no_price:
        found.append("No price in Langfuse, counted as $0: " + ", ".join(f"{m} ({n} calls)" for m, n in sorted(costs.no_price.items())))
    if costs.nobody:
        found.append(f"{show(costs.nobody / MICROS_PER_CENT)} of AI cost has no customer ID.")
    if abs(costs.missing) > max(100, len(costs.by_customer)):
        found.append(f"The customers add up to {show(costs.missing / MICROS_PER_CENT)} less than the whole. Something is missing.")
    if own is not None:
        ours, theirs = sum(own.values()), costs.total - costs.nobody
        if abs(ours - theirs) * 100 > max(ours, theirs) * slack_pct:
            found.append(f"Our own records say {show(ours / MICROS_PER_CENT)}, Langfuse says {show(theirs / MICROS_PER_CENT)}. Late data, lost data or a wrong price.")
    if money.currencies:
        found.append("Left out, other currency: " + ", ".join(f"{c.upper()} {n / 100:,.2f}" for c, n in sorted(money.currencies.items())))
    if costs.by_customer and money.by_customer and not set(costs.by_customer) & set(money.by_customer):
        found.append("No customer is on both lists. Do both use the Stripe customer ID?")
    return found


def text(rows: list[Row], costs: Costs, money: Money, top: int = 12) -> str:
    received, cost = sum(r.received for r in rows), sum(r.cost for r in rows)
    lose = [r for r in rows if r.flag in ("loses", "no_payment")]
    out = [f"{'customer':<16}{'received':>11}{'AI cost':>11}{'left':>11}  what"]
    out += [f"{r.customer:<16}{show(r.received):>11}{show(r.cost / MICROS_PER_CENT):>11}{show(r.left):>11}  {NEXT.get(r.flag, '')}" for r in rows[:top]]
    if len(rows) > top:
        out.append(f"... and {len(rows) - top} more")
    out += ["", f"All {len(rows)} customers: {show(received)} received, {show(cost / MICROS_PER_CENT)} AI cost, {show(received - cost / MICROS_PER_CENT)} left before your other costs."]
    out.append(f"{len(lose)} of them cost {show(-sum(r.left for r in lose))} more than they pay." if lose else "Nobody costs more than they pay.")
    for name, cents in [("payments without a customer", money.nobody), ("Stripe's fees that belong to no single payment", money.fees), *(("other movements: " + k, v) for k, v in sorted(money.unsorted.items()))]:
        if cents:
            out.append(f"Not in the list: {show(cents)} {name}.")
    return "\n".join(out)


def write_csv(path, rows: list[Row]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["customer_id", "received_usd", "ai_cost_usd", "left_usd", "flag"])
        w.writerows([r.customer, f"{r.received / 100:.2f}", f"{r.cost / 1e6:.6f}", f"{r.left / 100:.2f}", r.flag] for r in rows)
