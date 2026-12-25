"""Shop 1. The thank-you page delivers. Seen in many first versions. Do not copy it."""
import os

import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI()
DELIVERY = os.environ["DELIVERY_URL"]


@app.get("/thanks")
def thanks(email: str, item: str):
    if httpx.post(f"{DELIVERY}/places", json={"email": email, "what": item}, timeout=20).status_code >= 300:
        raise HTTPException(500, "Something went wrong")
    return "Thank you! Your place is booked."


@app.post("/webhook")
def webhook():
    return {"ignored": True}
