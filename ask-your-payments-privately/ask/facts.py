"""All the counting. No AI in this file. Each question has one function that returns facts for one answer."""
from dataclasses import dataclass, field
from datetime import date, timedelta

DOUBLE_DAYS = 3  # two equal payments this close together look like a double charge


@dataclass
class Facts:
    """What the program found. `lines` go to the model and to the screen. The lists are every number the answer may use."""
    verdict: str
    lines: list[tuple[str, str]]
    amounts: list[int] = field(default_factory=list)
    counts: list[int] = field(default_factory=list)
    days: list[date] = field(default_factory=list)
    months: list[tuple[int, int]] = field(default_factory=list)


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def nice(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def period(name: str, today: date) -> tuple[date, date, str]:
    first = today.replace(day=1)
    if name == "last_month":
        end = first - timedelta(days=1)
        return end.replace(day=1), end, f"{end:%B %Y}"
    if name == "all":
        return date.min, today, "the whole file"
    return first, today, f"{today:%B %Y} so far"


# [guide:charged_twice]
def charged_twice(customer, data, span):
    paid = sorted((p for p in data.payments if p.email == customer and p.ok and p.refunded < p.cents), key=lambda p: p.day)
    pairs = [(a, b) for a, b in zip(paid, paid[1:]) if a.cents == b.cents and (b.day - a.day).days <= DOUBLE_DAYS]
    if not pairs:
        return Facts("No, there is no sign of a double charge.", [("Payments checked", str(len(paid))), ("Equal payments within 3 days", "none")], counts=[len(paid), 3])
    a, b = pairs[-1]
    return Facts("Yes, this looks like a double charge.", [("Amount of each payment", money(a.cents)), ("First payment", nice(a.day)), ("Second payment", nice(b.day)), ("Given back so far", money(a.refunded + b.refunded))], [a.cents, a.refunded + b.refunded], [2], [a.day, b.day])
# [/guide:charged_twice]


def refund_status(customer, data, span):
    back = sorted((p for p in data.payments if p.email == customer and p.refunded), key=lambda p: p.day)
    if not back:
        return Facts("No refund is recorded for this customer.", [("Refunds found", "none")])
    p = back[-1]
    lines = [("Paid", f"{money(p.cents)} on {nice(p.day)}"), ("Refund recorded", money(p.refunded)), ("Refund date", nice(p.refund_day) if p.refund_day else "not in the file"), ("Kept", money(p.cents - p.refunded))]
    return Facts("Yes, the full amount was refunded." if p.refunded == p.cents else "Yes, a part of the payment was refunded.", lines, [p.cents, p.refunded, p.cents - p.refunded], [], [d for d in (p.day, p.refund_day) if d])


def customer_history(customer, data, span):
    paid = [p for p in data.payments if p.email == customer and p.ok]
    if not paid:
        return Facts("No payment from this customer is in the file.", [("Payments", "none")])
    net, last = sum(p.cents - p.refunded for p in paid), max(paid, key=lambda p: p.day)
    return Facts("Here is what this customer has paid.", [("Payments", str(len(paid))), ("Total after refunds", money(net)), ("Last payment", f"{money(last.cents)} on {nice(last.day)}")], [net, last.cents], [len(paid)], [last.day])


def who_owes(customer, data, span):
    late = sorted((i for i in data.invoices if i.due < data.today), key=lambda i: i.due)
    if not late:
        return Facts("Nobody is late.", [("Late invoices", "none")])
    total, old = sum(i.cents for i in late), late[0]
    data.table = [("Customer", "Amount", "Was due")] + [(i.name, money(i.cents), nice(i.due)) for i in late]
    return Facts("Some invoices are late.", [("Late invoices", str(len(late))), ("Total late", money(total)), ("Oldest was due", nice(old.due)), ("Amount of the oldest", money(old.cents))], [total, old.cents], [len(late)], [old.due])


def total_sales(customer, data, span):
    a, b, label = span
    paid = [p for p in data.payments if p.ok and a <= p.day <= b]
    gross, back = sum(p.cents for p in paid), sum(p.refunded for p in paid)
    return Facts(f"Sales for {label}.", [("Payments", str(len(paid))), ("Charged", money(gross)), ("Refunded from these", money(back)), ("Left after refunds", money(gross - back))], [gross, back, gross - back], [len(paid)], months=[(b.year, b.month)])


def failed_payments(customer, data, span):
    a, b, label = span
    bad = [p for p in data.payments if not p.ok and a <= p.day <= b]
    if not bad:
        return Facts(f"No failed payments in {label}.", [("Failed payments", "none")], months=[(b.year, b.month)])
    total, reasons = sum(p.cents for p in bad), sorted({p.reason for p in bad if p.reason})
    data.table = [("Customer", "Amount", "Day", "Reason")] + [(p.name, money(p.cents), nice(p.day), p.reason) for p in bad]
    return Facts(f"Some payments failed in {label}.", [("Failed payments", str(len(bad))), ("Total", money(total)), ("Different reasons", str(len(reasons)))], [total], [len(bad), len(reasons)], months=[(b.year, b.month)])


# The fixed set. Each entry: function, needs a customer, what it answers (the model reads this line).
QUESTIONS = {
    "charged_twice": (charged_twice, True, "Was one customer charged twice, or billed two times for the same thing?"),
    "refund_status": (refund_status, True, "Did one customer get a refund, how much, and when? Where is the refund?"),
    "customer_history": (customer_history, True, "How much has one customer paid so far, how often, and when was the last payment?"),
    "who_owes": (who_owes, False, "Which invoices are late? Who still owes us money, and how much?"),
    "total_sales": (total_sales, False, "How much did we sell or take in during a period?"),
    "failed_payments": (failed_payments, False, "Which payments failed or were declined during a period?"),
}
