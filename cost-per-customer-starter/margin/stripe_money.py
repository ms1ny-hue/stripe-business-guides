"""What each customer really paid: after refunds, disputes and card fees, in the month that the payment was for."""
from collections import defaultdict
from dataclasses import dataclass, field

from .money import cents_in

DAY = 86_400
YEAR_BACK = 400 * DAY  # a yearly payment from last January still pays for this month
SALES = {"charge", "payment"}
BACK = {"refund", "refund_failure", "payment_refund", "payment_failure_refund", "adjustment"}  # a dispute is an adjustment
FEES = {"stripe_fee", "stripe_fx_fee", "tax_fee"}


class LiveKey(RuntimeError):
    pass


def sandbox_client(key: str):
    if key.startswith(("sk_live_", "rk_live_")):
        raise LiveKey("This is a live key. This code is for a Stripe sandbox only.")
    if not key.startswith(("sk_test_", "rk_test_")):
        raise LiveKey("Use a sandbox key that starts with rk_test_ or sk_test_.")
    from stripe import StripeClient

    return StripeClient(key)


@dataclass
class Money:
    by_customer: dict[str, int]  # cents
    nobody: int = 0  # payments without a customer, such as some one-time sales
    fees: int = 0  # Stripe's fees that belong to no single payment: real costs, but not one customer's
    unsorted: dict[str, int] = field(default_factory=dict)  # movements that we could not give to anyone, by type
    currencies: dict[str, int] = field(default_factory=dict)  # left out: another currency than the one asked for


def read_money(client, start: int, end: int, currency: str = "usd") -> Money:
    """start and end are Unix seconds. Reads every movement on the Stripe balance, so refunds and fees are in."""
    since, by, out = start - YEAR_BACK, defaultdict(int), Money({})
    periods = paid_periods(client, since, end)
    window = {"gte": since, "lt": end + 45 * DAY}  # a refund next month still belongs to the payment it undoes
    # [guide:stripe]
    params = {"created": window, "limit": 100, "expand": ["data.source", "data.source.charge"]}
    for move in client.v1.balance_transactions.list(params=params).auto_paging_iter():
        charge = charge_of(move)
        once = charge.created if charge else move.created
        paid_from, paid_to = periods.get(getattr(charge, "payment_intent", None), (once, once))
        part = cents_in(move.net, paid_from, paid_to, start, end)  # net: after the fee. Refunds are negative.
        if move.type.startswith("payout") or not part:
            continue
        if move.currency != currency:
            out.currencies[move.currency] = out.currencies.get(move.currency, 0) + part
        elif move.type in FEES:
            out.fees += part
        elif not charge:
            out.unsorted[move.type] = out.unsorted.get(move.type, 0) + part
        elif charge.customer:
            by[charge.customer] += part  # we did not expand it, so this is the ID
        else:
            out.nobody += part
    # [/guide:stripe]
    out.by_customer = dict(by)
    return out


def charge_of(move):
    source = move.source
    if move.type in SALES:
        return source if getattr(source, "object", None) == "charge" else None
    charge = getattr(source, "charge", None) if move.type in BACK else None  # the source is a refund or a dispute
    return charge if charge and not isinstance(charge, str) else None


def paid_periods(client, since: int, end: int) -> dict[str, tuple[int, int]]:
    """Payment -> the days it paid for, read from the invoice. A one-time payment has no invoice and is not in here."""
    found = {}
    params = {"created": {"gte": since - 35 * DAY, "lt": end + 45 * DAY}, "status": "paid", "limit": 100, "expand": ["data.invoice"]}
    for paid in client.v1.invoice_payments.list(params=params).auto_paging_iter():
        intent = getattr(paid.payment, "payment_intent", None)
        lines = [x.period for x in paid.invoice.lines.data if x.period]
        if intent and lines:
            found[intent if isinstance(intent, str) else intent.id] = min(x.start for x in lines), max(x.end for x in lines)
    return found
