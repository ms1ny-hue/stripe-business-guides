# Match payouts with the bank

> Late is not missing.

Match each Stripe payout with one line of our bank data.

- First by reference or trace ID, then by exact amount and a date window that starts at `arrival_date`.
- One bank line can belong to one payout only. Make the database enforce it.
- Wait three business days before you call a payout late. Weekends and bank holidays do not count. Use our country's bank holidays, and tell me where the list comes from.
- If the reference fits and the amount does not, report both amounts. Do not guess why.
- Look at the status of payouts from the last 14 days again. Stripe says that a payout can show as paid and fail later.
- Reading the same bank file twice must not create new lines. Two real lines that look the same must stay two lines.

Done when: tests cover a late deposit, a missing one, two payouts of the same amount with only one bank line, a failed payout, and a second import of the same file.
