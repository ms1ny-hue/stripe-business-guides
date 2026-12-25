# Charge for extra use

> Optional. Send each day's use to Stripe, once.

Only do this after we have decided on a price and told our customers. Work in a Stripe sandbox.

Send the number of answers per customer and day to a Stripe meter.
- Count from our own records, not from Langfuse. Do not count answers that failed.
- Send one number per customer for a day that is over. Give each one a fixed identifier made from the meter, the day and the customer.
- Stripe promises to drop a repeated identifier for at least 24 hours, not forever. So write down what we have sent, before and after, and never send a day twice. If it is unclear and more than 23 hours old, stop and ask a person.
- Stripe takes usage for the past 35 days only, and usage that arrives after an invoice is final may never be billed. Tell me which day we must have finished by.
- Listen for Stripe's reports about usage that it could not accept.

Read Stripe's current pages on recording usage first. Tell me if they recommend another product for our case.

Done means: run the job twice today and once with a clock set two weeks ahead, and the total in Stripe has not changed.
