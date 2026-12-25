"""A small stand-in for Stripe. It knows only what this example needs: a checkout, a list of checkouts, and signed messages.

It follows Stripe's documentation as read in December 2026. It is not Stripe. Before you rely on your shop, run it
against a real Stripe sandbox.
"""
import hashlib
import hmac
import json
import os
import time
import uuid

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

app = FastAPI()
SECRET = os.environ["STRIPE_WEBHOOK_SECRET"]
SHOP = os.environ["SHOP_URL"]
sessions: dict[str, dict] = {}
events: list[dict] = []


def sign(body: bytes, secret: str = SECRET, at: int | None = None) -> str:
    at = at or int(time.time())
    return f"t={at},v1={hmac.new(secret.encode(), f'{at}.'.encode() + body, hashlib.sha256).hexdigest()}"


def shown(session: dict, expand: bool) -> dict:
    out = {**session}
    if not expand or not session["payment_intent"]["id"]:
        out["payment_intent"] = session["payment_intent"]["id"]
    return out


def send(event: dict) -> int:
    """One delivery try. Returns the shop's status, or 0 if nobody answered."""
    body = json.dumps(event).encode()
    try:
        return httpx.post(f"{SHOP}/webhook", content=body, timeout=8, headers={"content-type": "application/json", "stripe-signature": sign(body)}).status_code
    except httpx.HTTPError:
        return 0


def tell(kind: str, session: dict) -> dict:
    event = {"id": f"evt_{uuid.uuid4().hex}", "object": "event", "type": kind, "api_version": "2026-12-16", "created": int(time.time()), "livemode": False, "data": {"object": json.loads(json.dumps(shown(session, False)))}}
    events.append({"event": event, "delivered": False, "tries": 0})
    return events[-1]


@app.post("/_pay")
async def pay(request: Request):
    """A customer pays. how = card, or bank (the money comes later, or never)."""
    want = await request.json()
    sid, cents, bank = want.get("id") or f"cs_test_{uuid.uuid4().hex}", want.get("cents", 4800), want.get("how") == "bank"
    sessions[sid] = {
        "id": sid, "object": "checkout.session", "status": "complete", "payment_status": "unpaid" if bank else "paid", "created": int(time.time()) - want.get("days_ago", 0) * 86400, "livemode": False,
        "amount_total": cents, "currency": "usd", "customer_details": {"email": want.get("email", "dana@example.com")}, "metadata": {"item": want.get("item", "bread class")},
        "payment_intent": {"id": f"pi_{uuid.uuid4().hex}", "object": "payment_intent", "status": "processing" if bank else "succeeded",
                           "latest_charge": {"id": f"ch_{uuid.uuid4().hex}", "object": "charge", "refunded": False, "amount_refunded": 0}},
    }
    if want.get("how") == "open":  # the customer is still on the payment page
        sessions[sid].update(status="open", payment_status="unpaid", payment_intent={"id": None, "status": "requires_payment_method", "latest_charge": None})
    else:
        tell("checkout.session.completed", sessions[sid])
    return {"id": sid}


@app.post("/_bank")
async def bank(request: Request):
    want = await request.json()
    s = sessions[want["id"]]
    ok = want["ok"]
    s["payment_status"], s["payment_intent"]["status"] = ("paid", "succeeded") if ok else ("unpaid", "requires_payment_method")
    tell("checkout.session.async_payment_succeeded" if ok else "checkout.session.async_payment_failed", s)
    return {}


@app.post("/_refund")
async def refund(request: Request):
    s = sessions[(await request.json())["id"]]
    s["payment_intent"]["latest_charge"].update(refunded=True, amount_refunded=s["amount_total"])
    return {}


@app.post("/_deliver")
async def deliver_messages(request: Request):
    """Send every message that the shop has not accepted yet, once. again = also repeat the accepted ones."""
    again, out = (await request.json()).get("again", False), []
    for row in list(events):
        if row["delivered"] and not again:
            continue
        status = await run_in_threadpool(send, row["event"])
        row["tries"] += 1
        row["delivered"] = row["delivered"] or 200 <= status < 300
        out.append(status)
    return {"answers": out}


@app.post("/_give_up")
def give_up():
    """Stripe tries for up to three days. After that it stops."""
    for row in events:
        row["delivered"] = True
    return {}


@app.get("/v1/checkout/sessions/{sid}")
def one(sid: str, request: Request):
    if sid not in sessions:
        raise HTTPException(404, {"error": {"type": "invalid_request_error"}})
    return shown(sessions[sid], any(v.startswith("payment_intent") for k, v in request.query_params.multi_items() if k.startswith("expand")))


@app.get("/v1/checkout/sessions")
def listed(request: Request):
    q = request.query_params
    rows = sorted(sessions.values(), key=lambda s: s["created"], reverse=True)
    rows = [s for s in rows if s["created"] >= int(q.get("created[gte]", 0)) and s["status"] == q.get("status", s["status"])]
    if "starting_after" in q:
        ids = [s["id"] for s in rows]
        rows = rows[ids.index(q["starting_after"]) + 1:]
    n = min(int(q.get("limit", 10)), int(os.environ.get("PAGE_MAX", "100")))
    return {"object": "list", "url": "/v1/checkout/sessions", "has_more": len(rows) > n, "data": [shown(s, False) for s in rows[:n]]}


@app.exception_handler(HTTPException)
async def as_stripe(_, problem: HTTPException):
    from fastapi.responses import JSONResponse
    return JSONResponse(problem.detail if isinstance(problem.detail, dict) else {"error": {"message": str(problem.detail)}}, problem.status_code)
