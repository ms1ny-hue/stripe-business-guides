# Read what they really paid

> After refunds, disputes and fees, in the right month.

Write a function that returns how much money we received per Stripe customer for one month, in whole cents.

- Read the balance transactions, with a restricted key that can only read. Use net amounts, so that fees are off. Refunds and disputes come off the customer and the month of the payment that they undo.
- A yearly plan belongs to twelve months. Find the invoice of the payment and spread the money over the days that it covers. The parts must add up to the payment, to the cent.
- Do not mix currencies. List what you left out.
- Payments without a customer, and Stripe's own fees, get their own lines. Do not share them out.
- Check the field names in Stripe's current API reference. The link between a payment and its invoice has changed over the years.

Done means these tests pass: a monthly plan, a yearly plan, a plan that starts on the 15th, a refund in the next month, a dispute, a one-time sale one second before midnight at the end of the month. Then run it in our Stripe sandbox and compare the total with Stripe's own balance report for the same month.
