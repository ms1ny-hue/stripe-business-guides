"""A small page to read a file and press Yes. For one person on this computer only: it has no sign-in."""
import html
import json
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

TOKEN, PORT = secrets.token_urlsafe(16), int(os.environ.get("DESK_PORT", 8765))
SAYS = {"fight": "Yes, send this answer", "give_back": "Give the money back", "change": "Write it again, with my note"}


def page(office) -> str:
    e, cards = html.escape, []
    for (d,) in office.db.execute("select dispute from opened order by at").fetchall():
        v = office.waiting(d)
        if not v:
            cards.append(f"<section><h2>{e(d)}</h2><p>Done: {e(str(office.result(d)))}</p></section>"); continue
        f = v["facts"]
        proof = "".join(f"<li>{e(p['label'])}: <b>{e(p.get('file') or p['text'])}</b></li>" for p in f["pieces"])
        missing = "".join(f"<p><b>Not sent:</b> {e(x)}</p>" for x in f["not_sent"])
        buttons = "".join(f"<button name=say value={k}>{e(t)}</button> " for k, t in SAYS.items())
        cards.append(f"<section><h2>{e(f['what'])}, {e(f['amount'])}</h2><p>{e(f['claim'])}. {'An inquiry, not yet a dispute. ' if f['inquiry'] else ''}Answer before <b>{e(f['due'])}</b>.</p>"
                     f"<p>The rules say: <b>{e(f['advice'].replace('_', ' '))}</b>. {e(f['why'])}</p><ul>{proof}</ul>{missing}<blockquote>{e(v['letter'])}</blockquote><p><small>Written by {e(v['written_by'])}</small></p>"
                     f"<form method=post><input type=hidden name=token value={TOKEN}><input type=hidden name=dispute value={e(d)}><input type=hidden name=seal value={e(v['seal'])}>"
                     f"<label>Your name <input name=who required></label> <label>Note <input name=note></label><p>{buttons}</p></form></section>")
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Disputes</title><style>body{font:17px/1.5 system-ui;max-width:720px;margin:2rem auto;padding:0 1rem}"
            "section{border:1px solid #999;border-radius:10px;padding:0 1rem 1rem;margin:1rem 0}button,input{font:inherit;padding:.5rem}</style><h1>Disputes that wait for you</h1>" + ("".join(cards) or "<p>None.</p>"))


def serve(office):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, text, kind="text/html; charset=utf-8", **more):
            self.send_response(status); self.send_header("content-type", kind)
            for k, v in more.items():
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(text.encode())

        def at_home(self):
            """Refuses a website that points its own name at this computer."""
            return self.headers.get("host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}") or self.reply(403, "Only from this computer.")

        def do_GET(self):
            if self.at_home():
                self.reply(200, page(office))

        def do_POST(self):
            body = self.rfile.read(min(int(self.headers.get("content-length", 0)), 1_000_000))
            if self.path == "/webhook":
                return self.webhook(body)
            if not self.at_home():
                return
            f = {k: v[0] for k, v in parse_qs(body.decode()).items()}
            if not secrets.compare_digest(f.get("token", ""), TOKEN):
                return self.reply(403, "Open the page again.")
            if f.get("say") in SAYS and f.get("who", "").strip():
                office.decide(f["dispute"], f["say"], f["seal"], f["who"].strip()[:80], f.get("note", "")[:500])
            self.reply(303, "", location="/")

        def webhook(self, body):
            import stripe
            try:
                event = stripe.Webhook.construct_event(body, self.headers.get("stripe-signature", ""), os.environ["STRIPE_WEBHOOK_SECRET"])
            except (KeyError, ValueError, stripe.SignatureVerificationError):
                return self.reply(400, "Not from Stripe")
            if event["type"] == "charge.dispute.created":
                office.open(event["data"]["object"]["id"])
            self.reply(200, json.dumps({"ok": True}), "application/json")

        def log_message(self, *a):
            pass

    print(f"Open http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
