# Cost per customer: Stripe + Langfuse

Everyone pays the same price. Not everyone costs the same. This code puts the AI cost of each customer next to what
that customer really paid, and shows who costs more than they pay.

By Michael Stanat. Reference code for the guide "Which customers cost more than they pay?" on agenticfinancehq.com.
Not a finished product. Independent: neither Stripe nor Langfuse wrote or approved it.

## Try it, with no key and no account

You need Python 3.11 or newer.

    python -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    python demo.py
    pytest

## What is in here

| File | What it does |
| --- | --- |
| `margin/ai.py` | A small AI feature. Each call is sent to Langfuse with the Stripe customer ID, the model and the token counts. Not the words. |
| `margin/guard.py` | The limit check before each call, in its own small database. Works when Langfuse is down. |
| `margin/prices.py` | What each AI costs. **Example prices.** No price means an error, not $0. |
| `margin/langfuse_costs.py` | Reads the cost per customer from Langfuse, and checks that nothing is missing. |
| `margin/stripe_money.py` | What each customer paid after refunds, disputes and fees, in the month that the payment was for. |
| `margin/report.py` | Puts both next to each other, and lists the reasons not to trust the list yet. |
| `margin/meter.py` | Optional: sends the number of answers to a Stripe meter, once per customer and day. |
| `nightly.py` | The job that does all of it. |

## With a Langfuse of your own

    docker compose -f local-langfuse/compose.yml up -d     # see local-langfuse/README.md
    set -a && cp .env.example .env && . ./.env && set +a
    python setup_langfuse.py                               # prices first: they only count for later calls
    python load_demo.py                                    # 4,519 made-up chats of 40 made-up customers

## With a Stripe sandbox

Make a restricted sandbox key that can only read balance transactions, charges, refunds, disputes and invoices, and put
it in `.env` as `STRIPE_API_KEY`. Then `python nightly.py 2026-11 --csv out/list.csv`. Live keys are refused.
We have not run this part against a real Stripe account. We ran it against a stand-in, and sent the requests to
Stripe's own test server (stripe-mock), which checks their form.

## Know its limits

- Months are in UTC. All money must be in one currency. AI prices are in dollars.
- A subscription payment is spread over the days that its invoice covers. An invoice with lines for different periods
  is spread from the first day to the last.
- SQLite fits one server. With more than one, move the two tables of `guard.py` to your main database.
- "Left" is what remains after AI cost and card fees. Your people, your servers and your taxes are not in it.
- The nightly job reads up to 13 months of balance history each time. With a big account, store what you have read.
