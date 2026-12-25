# Find out which numbers we compare today

> Look first. Change nothing.

Read this code base and answer in plain words. Do not change any file.

1. Where does our sales report get its number? Does it count orders, payments or invoices? Does it include cash, gift cards, tips, tax, shipping, orders that failed or orders that were canceled?
2. Which time zone does it use for "a day"?
3. Which Stripe ID do we save with an order: Checkout Session, PaymentIntent or charge? Can we get from it to the charge ID?
4. When does an order become "paid" in our data? Show the exact line. Can that happen without a payment that succeeded?
5. Do we read payouts or balance transactions anywhere? Do we have the bank's data in any form?

End with a table: number, where it comes from, what it leaves out. Then list the three places where our report and the bank can differ for a reason that is our own mistake.

Done when: every answer names a file and a line, and nothing was changed.
