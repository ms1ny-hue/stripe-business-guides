"""Optional: tell Stripe how many answers each customer used, so that Stripe can charge for extra use.

The count comes from our own records and not from Langfuse. A tool that watches may miss a call. A bill may not.
"""
import time
from datetime import UTC, date, datetime, timedelta

from .guard import Guard


class AskAPerson(RuntimeError):
    pass


# [guide:meter]
def send_day(client, guard: Guard, day: str, event_name: str = "ai_answers", now: float | None = None) -> list[str]:
    """Sends one number per customer for one finished day. Safe to run again, today or in two weeks."""
    now, sent = now or time.time(), []
    today = datetime.fromtimestamp(now, UTC).date()
    if not today - timedelta(days=34) <= date.fromisoformat(day) < today:
        raise ValueError("Send a day that is over and not older than 34 days. Stripe refuses usage older than 35 days.")
    noon = int(datetime.fromisoformat(f"{day}T12:00:00+00:00").timestamp())
    for customer, answers in sorted(guard.answers_on(day).items()):
        identifier = f"{event_name}-{day}-{customer}"
        with guard.db() as db:
            new = "insert into sent values (?, ?, ?, ?, 'sending', ?) on conflict do nothing"
            fresh = db.execute(new, (identifier, customer, day, answers, int(now))).rowcount
            old = "select value, state, at from sent where identifier = ?"
            value, state, at = db.execute(old, (identifier,)).fetchone()
        if state == "sent":
            continue
        if not fresh and now - at > 23 * 3600:
            # Stripe drops a repeated identifier for at least 24 hours. After that, a second try could count twice.
            raise AskAPerson(f"{identifier}: did Stripe get this? Look there, then mark it by hand.")
        payload = {"stripe_customer_id": customer, "value": str(value)}
        event = {"event_name": event_name, "identifier": identifier, "timestamp": noon, "payload": payload}
        client.v1.billing.meter_events.create(params=event)
        with guard.db() as db:
            db.execute("update sent set state = 'sent' where identifier = ?", (identifier,))
        sent.append(identifier)
    return sent
# [/guide:meter]
