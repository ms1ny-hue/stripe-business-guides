# Run it every day, and safely twice

> For Airflow, cron or whatever we use.

Turn the check into a daily job with the scheduler that this project already uses. If there is none, use the simplest one that runs days that were missed.

- Steps: find payouts, take them apart, compare with the bank and the orders, tell someone.
- Use the date of the run in every step. Never today's date.
- Running the same day twice changes nothing: use Stripe's IDs as keys, and update instead of adding.
- A day without a payout must still run the comparison. That is when a late deposit is noticed.
- After three missed days, all three are done, oldest first.
- If the job itself fails, someone hears about it.

Then prove it: run ten days, run the same ten days again and compare the tables. Kill the job in the middle of a day, start it again and compare.

Done when: you show me the row counts before and after, and they are equal.
