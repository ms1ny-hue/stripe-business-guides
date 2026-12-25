# Get payouts and their lines from Stripe

> Read only, sandbox first.

Add a small module that reads payouts from Stripe with the official library.

- List payouts by `arrival_date`, for a range of days. Then list the balance transactions with `payout` set to each payout's ID. Go through all pages.
- Check `reconciliation_status`. `completed`: go on. `in_progress`: stop and try again later. `not_applicable`: a manual or instant payout, so tell a person.
- Keep only the fields that we need. Do not store customer names, emails or card details.
- The key comes from the environment. Refuse keys that start with `sk_live_` or `rk_live_` until I tell you to change that. Never log a key.
- Add a stand-in with the same functions that reads a JSON file, so that every test runs without a network.

Tell me which read permissions a restricted key needs, with the link to Stripe's page where you read it.

Done when: the tests run offline, and one test proves that a live key is refused.
