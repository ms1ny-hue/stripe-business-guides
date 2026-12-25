"""Shop 3. Checks the signature, says thanks fast, then delivers from memory. It looks professional. Do not copy it."""
import os

import httpx
import stripe
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

app = FastAPI()
DELIVERY = os.environ["DELIVERY_URL"]


def deliver(email: str, item: str) -> None:
    httpx.post(f"{DELIVERY}/places", json={"email": email, "what": item}, timeout=20).raise_for_status()


# [guide:trap]
@app.post("/webhook")
async def webhook(request: Request, background: BackgroundTasks):
    try:
        event = stripe.Webhook.construct_event(
            await request.body(), request.headers.get("stripe-signature", ""), os.environ["STRIPE_WEBHOOK_SECRET"])
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400)
    if event.type == "checkout.session.completed":
        session = event.data.object
        background.add_task(deliver, session.customer_details.email, session.metadata["item"])
    return {"ok": True}  # Stripe hears "got it". From here on, only this program's memory knows about the order.
# [/guide:trap]


@app.get("/thanks")
def thanks():
    return "Thank you!"
