# Split in whole cents, and keep a book

> The sum always adds up, and you can say who is owed what

Write one function that turns a payment into shares, and our own table of shares. No calls to Stripe yet.

- Whole cents everywhere. Percentages are rounded once for each seller, and our cut is what remains.
- Refuse shares that are larger than the payment, a seller who is in the list twice, and amounts that are not whole cents.
- Return what is left of our cut after Stripe's card fee, and warn when it is below zero.
- One row for each order and seller: the share, waiting or sent, the transfer's number, what came back, and what the seller still owes us.

Prove it: test 1,000 random splits and show that shares plus our cut are always the exact payment. Show the smallest price at which our normal cut still covers the card fee.
