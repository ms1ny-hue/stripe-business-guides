# Find orders that say "paid", but were never paid

> This one finds real losses.

Write a check that compares our orders with the lines of our payouts.

- Take every order that our system calls paid and that is older than a grace period. The grace period must be longer than our payout schedule plus the days until a sale is ready.
- An order is fine if its charge is in some payout. Otherwise report it: order number, date, amount, and whether it has no payment at all or a payment that is in no payout yet.
- Leave out orders that were paid in another way, such as cash. Say how you know which ones these are.
- Leave out orders from before the first payout that we have saved.
- Only report. Do not change any order, and do not contact any customer.

First run it over the last 90 days and show me the list. Then find the code path that let the oldest one become "paid".

Done when: a test with one order without a payment, one that is too new and one paid in cash reports exactly one.
