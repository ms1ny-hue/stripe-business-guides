"""Delivers what was paid for. Runs next to the shop, as its own process:  python -m shop.worker"""
import logging
import sys
import time

import httpx
import stripe

from . import book
from .config import Config, load, stripe_client

log = logging.getLogger("worker")


class NotYet(Exception):
    """The delivery side did not take the order this time."""


def item_of(session) -> str:
    return (session.metadata.to_dict() if session.metadata else {}).get("item", "")


# [guide:deliver]
def deliver(http: httpx.Client, config: Config, session) -> None:
    """Hand over the goods. The label stays the same on every try, so the other side can see a repeat."""
    answer = http.post(
        f"{config.delivery_url}/places",
        json={"email": session.customer_details.email, "what": item_of(session)},
        headers={"Idempotency-Key": f"order-{session.id}"},
    )
    if answer.status_code >= 300:
        raise NotYet(f"delivery answered {answer.status_code}")
# [/guide:deliver]


def fully_refunded(session) -> bool:
    charge = session.payment_intent.latest_charge if session.payment_intent else None
    return bool(charge and charge.refunded)


# [guide:work]
def work_once(db, client: stripe.StripeClient, http: httpx.Client, config: Config) -> str | None:
    """Do one due order. Returns what became of it, or None if nothing is due."""
    order = book.claim(db, config.lease_seconds)
    if order is None:
        return None
    try:
        # The message was only a doorbell. Ask Stripe how things stand now.
        session = client.v1.checkout.sessions.retrieve(
            order["session_id"], {"expand": ["payment_intent.latest_charge"]})
        if session.payment_status == "unpaid":
            if session.status != "expired" and not payment_failed(session):
                book.later(db, session.id, "waiting", 6 * 3600, "not paid yet: still at checkout, or a slow bank payment")
                return "waiting"
            book.finish(db, session.id, "not_paid")
            return "not_paid"
        if fully_refunded(session):
            book.finish(db, session.id, "refunded")
            return "refunded"
        deliver(http, config, session)
        book.finish(db, session.id, "delivered")
        return "delivered"
    except Exception as problem:  # also a bug of ours: one strange order must not stop all the others
        if order["tries"] >= config.max_tries:
            book.later(db, order["session_id"], "needs_a_person", 0, repr(problem))
            log.error("order %s needs a person: %r", order["session_id"], problem)
            return "needs_a_person"
        wait = min(config.first_wait * 2 ** (order["tries"] - 1), 3600)  # 5 s, 10 s, 20 s ... one hour
        book.later(db, order["session_id"], "to_do", wait, repr(problem))
        log.warning("order %s: try %s did not work, next in %.0f s: %r", order["session_id"], order["tries"], wait, problem)
        return "try_later"
# [/guide:work]


def payment_failed(session) -> bool:
    """A bank payment that was sent and came back. Stripe then sets the payment to need a new payment method."""
    return session.status == "complete" and bool(session.payment_intent) and session.payment_intent.status in ("requires_payment_method", "canceled")


def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    config = load()
    db, client = book.open_book(config.db), stripe_client(config)
    with httpx.Client(timeout=20) as http:
        while True:
            if work_once(db, client, http, config) is None:
                time.sleep(min(1.0, config.first_wait))


if __name__ == "__main__":
    main()
