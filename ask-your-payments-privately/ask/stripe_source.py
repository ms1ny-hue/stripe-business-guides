"""Optional: reads payments from a Stripe sandbox with a restricted, read-only key. It never writes."""
from datetime import UTC, datetime

from .load import Invoice, Payment


# [guide:key]
def must_be_read_only(key: str) -> str:
    if key.startswith(("sk_live_", "rk_live_")):
        raise ValueError("This is a live key. This sample works with a Stripe sandbox only.")
    if not key.startswith("rk_test_"):
        raise ValueError("Use a restricted key that starts with rk_test_. Give it Read on Charges and Invoices, and None on the rest.")
    return key
# [/guide:key]


def load(key: str, limit=1000, client=None):
    if client is None:
        import stripe
        client = stripe.StripeClient(must_be_read_only(key))
    day = lambda s: datetime.fromtimestamp(s, UTC).date()  # noqa: E731
    payments, invoices = [], []
    for c in client.v1.charges.list({"limit": 100}).auto_paging_iter():
        if c.currency != "usd":
            continue
        who = c.billing_details
        payments.append(Payment(c.id, day(c.created), c.amount, c.amount_refunded, None, c.status == "succeeded", c.failure_code or "", (who and who.name) or "", ((who and who.email) or "").lower()))
        if len(payments) >= limit:
            break
    for i in client.v1.invoices.list({"limit": 100, "status": "open"}).auto_paging_iter():
        if i.currency == "usd" and i.due_date:
            invoices.append(Invoice(i.id, i.customer_name or "", (i.customer_email or "").lower(), i.amount_remaining, day(i.due_date)))
        if len(invoices) >= limit:
            break
    return payments, invoices
