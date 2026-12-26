# Sell a lesson

Put a price on a video, and let people watch it when they paid. Stripe takes the payment, Mux plays the video, and this small site stands between them and decides who may come in. The demo runs on your computer with play money: no accounts, no keys.

By Michael Stanat. Goes with the guide "Turn what you know into a business" on agenticfinancehq.com.

## Run it

You need Node 22.13 or newer.

```
npm install
npm run demo      # open http://localhost:4400 and buy a lesson with play money
npm test          # every test. One more needs stripe-mock
npm run types     # checks our calls against Stripe's and Mux's own types
```

In the demo, http://localhost:4401 plays your Stripe Dashboard. Refund a sale there, load the lesson again, and see the door close.

## What is where

| File | What it does |
|---|---|
| `lessons.json` | Your lessons: title, price in cents, length, free seconds, playback ID |
| `src/rules.mjs` | Who may watch, in ten lines. The guide's demo runs this file |
| `src/shop.mjs` | Opens Stripe's payment page, and keeps the book the same as what Stripe says |
| `src/passes.mjs` | Signs the passes for Mux: a full one, and one for the free seconds |
| `src/book.mjs` | Our own book, in SQLite |
| `src/server.mjs` | The site, the room for buyers, and the door for Stripe's messages |
| `src/pages.mjs` | The words and the look. Change these first |
| `src/standin.mjs` | Stand-ins for Stripe and Mux. They follow the documents, but they are not the real thing |
| `prompts/` | Eight prompts for your AI coding tool, for any language |

## With your own accounts

We have not done this step ourselves, so go slowly.

1. In the Mux Dashboard, open Assets, press Upload, choose your video, and open Advanced. Set `"playback_policies": ["signed"]`. Copy the playback ID into `lessons.json`.
2. In Mux, open Settings, Signing Keys, and make a key for Video. It is not the same as an API token.
3. In Stripe, make a sandbox. That is a practice copy of your account.
4. Copy `.env.example` to `.env` and fill it in.
5. Run `stripe listen --forward-to localhost:4400/stripe`, and `npm start`.
6. Pay with Stripe's test card 4242 4242 4242 4242, any future date, any three digits.

## Before you use it for real

- Put a real mail service where `src/server.mjs` prints mails. Without it, buyers cannot come back on another device.
- Add a limit on how often one visitor may ask for a sign-in link.
- SQLite fits one server. With more, move the book to PostgreSQL.
- One currency, one-time payments. A membership needs more events: a renewal, a card that fails, an end date.
- A pass that is already out works until its end time, also after a refund. Shorter passes close faster, but must be longer than the lesson.
- It does not stop somebody from filming the screen. Nothing does. Mux sells DRM, which makes copying harder, for a monthly fee.
- It refuses live keys. Take that out yourself, after your own tests.

MIT license. Reference code, not a finished product. Not affiliated with Stripe or Mux.
