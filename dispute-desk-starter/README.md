# Dispute desk

A customer disputes a card payment. Code gathers the proof and applies fixed rules. A model (or a built-in form) drafts one short letter. Then everything stops until a person says yes. The answer goes to Stripe once, even after a crash.

Built with [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) and Stripe. It goes with the guide [Should you fight this chargeback?](https://agenticfinancehq.com/resources/fight-this-chargeback) by Michael Stanat. Independent work, not written or approved by Stripe or LangChain.

## Try it. No account, no key

Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m desk demo        # stops, waits, loses power while sending, and still sends once
python -m pytest -q
```

Then play with three made-up disputes:

```bash
python -m desk samples
python -m desk inbox
python -m desk web         # a page to read the file and press Yes: http://127.0.0.1:8765
```

## Your own disputes, in a Stripe sandbox

1. Put your sandbox key in `STRIPE_SECRET_KEY`. Live keys are refused on purpose.
2. Replace `samples/orders.json` with a lookup in your own orders. `Office(..., orders=...)` shows the form.
3. Forward messages: `stripe listen --events charge.dispute.created --forward-to 127.0.0.1:8765/webhook`, and put its secret in `STRIPE_WEBHOOK_SECRET`.
4. Pay with Stripe's [dispute test card](https://docs.stripe.com/testing), for example 4000 0000 0000 2685 for "not received".
5. Run `python -m desk tick` every hour. It sends the reminders and finishes work that a crash interrupted.

## Where things are

| File | What it does |
| --- | --- |
| `desk/rules.json` | Which proof answers which claim, and the Stripe field for it |
| `desk/rules.py` | The advice, and the chance to win that you need |
| `desk/letter.py` | Drafts the letter, and throws away invented numbers |
| `desk/graph.py` | The steps, the stop, and the one place that sends |
| `desk/office.py` | New disputes, answers from people, reminders |
| `desk/gateway.py` | The four calls to Stripe, and the stand-in |

## Before you rely on it

This is reference code. The page has no sign-in and listens only on your own computer. The saved files (`data/`) hold names and addresses: protect them, and delete them when the dispute is over. SQLite is for one computer. For a team, use LangGraph's Postgres saver and a lock in that database. It answers by hand-picked fields: Visa Compelling Evidence 3.0, compliance disputes and appeals have their own steps at Stripe and are not covered. For an inquiry, "give it back" means a full refund, and the desk leaves that to you.
