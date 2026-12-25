"""A stand-in for whatever gives the customer what they paid for. Here: a tool that books places in an online class.

It can be told to fail or to be slow, so that the storms can break things at an exact moment.
"""
import asyncio

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

app = FastAPI()
places: list[dict] = []
labels: dict[str, int] = {}
mood = {"fail": 0, "slow_before": 0.0, "slow_after": 0.0, "seen": 0}


@app.post("/places")
async def book_place(request: Request, idempotency_key: str | None = Header(default=None)):
    body = await request.json()
    mood["seen"] += 1
    if mood["fail"] > 0:
        mood["fail"] -= 1
        return JSONResponse({"error": "down for repairs"}, 503)
    wait, mood["slow_before"] = mood["slow_before"], 0.0
    if wait:
        await asyncio.sleep(wait)
        if await request.is_disconnected():  # the shop fell over before we were done, so nothing was booked
            return JSONResponse({}, 499)
    if idempotency_key and idempotency_key in labels:  # the same label again: same place, no second one
        return {"place": labels[idempotency_key], "again": True}
    places.append({"email": body["email"], "what": body["what"]})
    if idempotency_key:
        labels[idempotency_key] = len(places)
    number = len(places)
    wait, mood["slow_after"] = mood["slow_after"], 0.0
    if wait:
        await asyncio.sleep(wait)
    return {"place": number}


@app.get("/_places")
def all_places():
    return {"places": places, "seen": mood["seen"]}


@app.post("/_mood")
async def set_mood(request: Request):
    mood.update(await request.json())
    return mood
