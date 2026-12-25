"""Shop 2. Stripe's message delivers, right away. No signature check, no memory. Do not copy it."""
import os

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

app = FastAPI()
DELIVERY = os.environ["DELIVERY_URL"]


@app.post("/webhook")
async def webhook(request: Request):
    event = await request.json()
    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        body = {"email": session["customer_details"]["email"], "what": session["metadata"]["item"]}
        answer = await run_in_threadpool(httpx.post, f"{DELIVERY}/places", json=body, timeout=20)
        if answer.status_code >= 300:
            raise HTTPException(500, "Could not deliver")
    return {"ok": True}


@app.get("/thanks")
def thanks():
    return "Thank you!"
