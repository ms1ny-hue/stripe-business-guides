# Paid and delivered

A small shop with FastAPI and Stripe that does not lose a paid order: it writes the order down before it says thanks, a separate worker delivers it, and a nightly check compares with Stripe.

It also holds three weaker shops that look fine, and nine storms that show where each one loses an order. It runs on your computer with a stand-in for Stripe: no account, no key, no real money.

By Michael Stanat. Goes with the guide "They paid. Did they get it?" on agenticfinancehq.com.

## Run it

You need Python 3.11 or newer, on Linux or a Mac.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python storms.py good    # the good shop in nine storms, about 10 seconds
.venv/bin/python storms.py         # all four shops, less than a minute
.venv/bin/python prove.py          # take one safety rule away at a time
.venv/bin/python -m pytest -q      # every test
```

## What is where

| File | What it does |
|---|---|
| `shop/app.py` | Takes Stripe's message and shows the thank-you page. Writes orders down, delivers nothing |
| `shop/book.py` | The order book, in SQLite |
| `shop/worker.py` | Asks Stripe, delivers, tries again, calls a person |
| `shop/nightly.py` | Finds paid checkouts that the book has never heard of |
| `weak_shops/` | Three shops that lose orders. Do not copy them |
| `standins/` | A small stand-in for Stripe, and one for the place that delivers |
| `storms.py`, `prove.py` | Break things on purpose and count what the customer got |
| `prompts/` | Seven prompts for your AI coding tool, for any language |

## With a Stripe sandbox

A sandbox is a practice copy of your Stripe account. Copy `.env.example` to `.env`, fill in your sandbox key and the secret that `stripe listen --forward-to 127.0.0.1:8000/webhook` prints. Load it with `set -a; . ./.env; set +a`. Then start three programs: `uvicorn shop.app:app`, `python -m shop.worker`, and something that answers at `DELIVERY_URL`. Create your payment page with `success_url` ending in `/thanks?session_id={CHECKOUT_SESSION_ID}`. We have not done this step ourselves.

## Before you use it for real

- Change `deliver` in `shop/worker.py` to your own delivery. If that side ignores the `Idempotency-Key` label, look up the order number there first.
- SQLite fits one server. With more than one, move the book to PostgreSQL and keep the two ideas: a unique order, and a claim that one worker wins.
- The shop refuses live keys, and accepts only `cs_test_` checkouts on the thank-you page. Take that out yourself, after your own tests.
- It handles one-time payments through Stripe Checkout and Payment Links. Subscriptions need more messages.

MIT license. Reference code, not a finished product. Not affiliated with Stripe or FastAPI.
