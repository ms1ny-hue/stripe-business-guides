"""The shop's front door. It writes orders down and says thanks. It never delivers anything itself."""
from typing import Annotated

import stripe
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from . import book
from .config import load, stripe_client

config = load()
client = stripe_client(config)
book.open_book(config.db).close()  # make the tables, or stop here if the disk says no


def db():
    return book.my_book(config.db)


app = FastAPI(title="Paid and delivered", docs_url=None, redoc_url=None, openapi_url=None)

LISTEN = {"checkout.session.completed", "checkout.session.async_payment_succeeded", "checkout.session.async_payment_failed"}


# [guide:webhook]
async def raw_body(request: Request) -> bytes:
    return await request.body()  # the exact bytes: Stripe signed these, not the parsed JSON


@app.post("/webhook")
def webhook(body: Annotated[bytes, Depends(raw_body)], stripe_signature: Annotated[str, Header()] = ""):
    try:
        event = stripe.Webhook.construct_event(body, stripe_signature, config.webhook_secret)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "This message is not from Stripe")
    if event.type in LISTEN:
        book.note(db(), event.data.object.id, "message")  # on disk before we say thanks
    return {"noted": True}
# [/guide:webhook]


WORDS = {
    "delivered": "Your place is booked. We also sent it to your email.",
    "waiting": "Thank you. The payment is not here yet. We write to you as soon as it is.",
    "not_paid": "This payment did not go through. You have not been charged.",
    "refunded": "This order was refunded.",
}


@app.get("/thanks", response_class=HTMLResponse)
def thanks(session_id: str):
    """The page after paying. It may arrive before Stripe's message, so it notes the order too. The worker asks Stripe
    whether it was paid, so opening this page with a made-up number gets nobody anything."""
    if not session_id.startswith("cs_test_") or len(session_id) > 200 or not session_id.isascii():
        raise HTTPException(404)
    state = book.state_of(db(), session_id)
    if state is None:
        try:
            client.v1.checkout.sessions.retrieve(session_id)
        except stripe.InvalidRequestError:
            raise HTTPException(404)
        book.note(db(), session_id, "thank_you_page")
    return f"<!doctype html><title>Thank you</title><p>{WORDS.get(state, 'Thank you. We are getting your order ready. This page can be closed.')}</p>"


@app.get("/health")
def health():
    """For your monitor. Not ok when a paid order has been open for more than ten minutes."""
    late = book.late(db())
    return {"ok": not late, "late_orders": len(late)}
