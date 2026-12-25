# Share a sale

Take one payment, send each seller their share when the work is done, and take the same part back when the customer gets a refund. It uses Stripe Connect, and runs on your computer with a stand-in for Stripe: no account, no key, no real money.

By Michael Stanat. Goes with the guide "How much of this sale is really yours?" on agenticfinancehq.com.

## Run it

You need Node 22.13 or newer.

```
npm install
npm run demo      # one week: a class, two sellers, a refund, a failed bank payment, a dispute, a debt
npm test          # every test. One more needs stripe-mock
npm run types     # checks our calls against Stripe's own types
```

## What is where

| File | What it does |
|---|---|
| `src/money.mjs` | Follows one sale to the last cent in three setups. The guide's calculators run this file |
| `src/split.mjs` | Turns a payment into shares |
| `src/calls.mjs` | Every call to Stripe, for all three setups |
| `src/desk.mjs` | The rules: when a share goes out, and when it comes back |
| `src/book.mjs` | Our own book, in SQLite |
| `src/server.mjs` | The address for Stripe's messages, and four small calls for your site |
| `src/standin.mjs` | The stand-in for Stripe. It follows the rules in Stripe's docs, but it is not Stripe |
| `check-books.mjs` | Compares the book with Stripe, share by share |
| `prompts/` | Nine prompts for your AI coding tool, for any language |

The desk runs the third setup: the customer pays you, and you send the shares later. Calls for the other two are in `calls.mjs`.

## With a Stripe sandbox

A sandbox is a practice copy of your Stripe account. Copy `.env.example` to `.env` and fill it in. Run `stripe listen --forward-to localhost:4300/stripe`, and `node --env-file=.env src/server.mjs`. We have not done this step ourselves.

## Before you use it for real

- Put your own sign-in in front of it. `OWN_KEY` is only for calls from your own server.
- SQLite fits one server. With more, move the book to PostgreSQL and keep the claim that one worker wins.
- One payment, one currency, US dollars. Subscriptions, partial captures, several disputes on one payment and refunds that fail later need more rules. Listen for `refund.failed`, and let a person look.
- If your platform's Stripe balance is paid out every day, refunds and shares can find it empty. Read Stripe's page on payouts with separate charges and transfers.
- It refuses live keys. Take that out yourself, after your own tests.

MIT license. Reference code, not a finished product. Not affiliated with Stripe.
