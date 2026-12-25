# Look at what we have

> Who gets money from a sale today, and who pays when it goes wrong

Read our code and tell me how money reaches everybody who is owed a part of a sale. Change nothing.

Answer in a table: who is owed something, how the amount is worked out, where it is written down, who sends it and when, and what happens to it when the customer gets a refund or disputes the payment.

Then list the gaps, the most expensive first. Look for these on purpose:
- Shares are worked out with decimals, or percentages are rounded one by one, so that the cents do not add up.
- A share goes out when the payment is only "processing", or before the work is done.
- A refund goes back to the customer, and nobody takes the seller's share back. Look at every place that can give a refund, the Stripe Dashboard included.
- Nobody can say today what each seller is owed.
- Your cut on the cheapest product is smaller than Stripe's card fee.

End with the three smallest changes that would help most.
