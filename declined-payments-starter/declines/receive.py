"""Receives Stripe's messages and saves one record per attempt. Sandbox only."""
from __future__ import annotations

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import stripe

from .rows import from_charge
from .store import INDEX, connect, create, save

WANTED = {"charge.pending", "charge.succeeded", "charge.failed"}


# [guide:receive]
def handle(body: bytes, signature: str, secret: str, store) -> tuple[int, str]:
    """Answers with a status code. `store` saves a list of records."""
    try:
        event = stripe.Webhook.construct_event(body, signature, secret).to_dict()
    except (ValueError, stripe.SignatureVerificationError):
        return 400, "not from Stripe"  # anyone can call this address, so check first
    if event["livemode"]:
        return 403, "this example takes sandbox payments only"
    if event["type"] not in WANTED:
        return 200, "not needed"
    try:
        store([from_charge(event["data"]["object"])])
    except Exception as problem:  # OpenSearch is down or full: say so, and Stripe sends it again later
        print("not saved:", type(problem).__name__)
        return 503, "try again"
    return 200, "saved"
# [/guide:receive]


class Server(BaseHTTPRequestHandler):
    secret, store = "", None

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        code, text = (413, "too large") if size > 1_000_000 else handle(self.rfile.read(size), self.headers.get("Stripe-Signature", ""), self.secret, type(self).store)
        self.send_response(code)
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *_):  # no addresses in the log
        pass


def main() -> None:
    Server.secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
    if not Server.secret.startswith("whsec_"):
        raise SystemExit("Set STRIPE_WEBHOOK_SECRET to the whsec_ value of your sandbox.")
    if os.environ.get("STRIPE_API_KEY", "").startswith(("sk_live_", "rk_live_")):
        raise SystemExit("Refused: this example never runs with a live key.")
    client = connect()
    create(client)
    Server.store = staticmethod(lambda records: save(client, records, INDEX))
    print("Listening on http://127.0.0.1:4242/webhook")
    ThreadingHTTPServer(("127.0.0.1", 4242), Server).serve_forever()


if __name__ == "__main__":
    main()
