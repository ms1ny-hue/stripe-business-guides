# Declined payments starter

Finds the reasons behind failed card payments: strangers testing stolen cards, a payment page that broke for one country, dead cards that are charged again and again, and the ordinary declines that are left.

It goes with the guide [Why did the payment fail?](https://agenticfinancehq.com/resources/why-did-the-payment-fail) by Michael Stanat. Independent reference code. Neither Stripe nor OpenSearch wrote or approved it. Sandbox only.

## Try it

You need Docker and Python 3.11 or newer. No Stripe account, no key.

```sh
docker compose up -d --wait          # OpenSearch, about 1.2 GB to download and 1.5 GB of memory
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python demo.py                       # 5,000 made-up payments, three hidden problems
pytest                               # tests/test_offline.py alone needs no Docker
docker compose down
```

**The demo has no password.** It listens on this computer only, and it is for made-up data only.

## What is where

| File | What it does |
| --- | --- |
| `declines/rows.py` | Turns a Stripe charge into one small record |
| `declines/codes.json` | 52 decline codes: what they mean, what to do, what to say |
| `declines/store.py` | The index, saving without doubles, deleting |
| `declines/questions.py` | The searches: card testing, a country that turned bad, dead cards, who has not paid |
| `declines/alerts.py` | Two alerts for OpenSearch's Alerting plugin |
| `declines/receive.py` | Receives Stripe's messages in a sandbox |
| `declines/sample.py` | The made-up shop |
| `security.py`, `compose.secure.yml` | Passwords, and three kinds of access |
| `prompts/` | Prompts for your AI coding tool |

## Connect a Stripe sandbox

```sh
stripe listen --events charge.pending,charge.succeeded,charge.failed --forward-to localhost:4242/webhook
STRIPE_WEBHOOK_SECRET=whsec_... python -m declines.receive
```

Then pay in your sandbox with Stripe's [test cards for declines](https://docs.stripe.com/testing#declined-payments). Set `metadata.kind` to `order` or `renewal` on your payments: the alerts leave renewals out, because a batch of retries looks like an attack. We tested the receiver with messages that we signed ourselves, not with a real sandbox.

## Before real payments

1. **Passwords and https.** Start from `compose.secure.yml` or a managed OpenSearch. Replace the demo certificates and set `OPENSEARCH_CA`. To try it first with the demo certificates: `docker compose -f compose.secure.yml cp opensearch:/usr/share/opensearch/config/root-ca.pem ca.pem`, then use `https://localhost:9201`.
2. **Access.** Run `security.py`. Give each person and program its own user and the smallest role.
3. **Less data.** Do you need names and emails? They are there so that support can find a caller. Remove them if nobody needs that.
4. **Deleting.** `python forget.py someone@example.com` and `python forget.py --older-than 400`. Run the second one every night.
5. **Network.** Never open the port to the internet.
6. **Copies.** Turn on snapshots. Your real record is in Stripe, so you can also rebuild the index from there.
7. **Live payments.** The receiver refuses them. Change that yourself, after the six steps above.

## Limits

- Tested with OpenSearch 3.10.1, opensearch-py 3.2.0, stripe 17.2.0 and Python 3.13, on one machine with 5,000 made-up payments. Nothing here says how it behaves with millions.
- The limits in the alerts (20 tries, 70 percent refused) fit the made-up shop. Choose yours after a look at a normal week.
- Amounts are in the smallest unit of the currency. The report adds them up as if there were one currency.
- `kind_of` can only guess unless you set the metadata.
