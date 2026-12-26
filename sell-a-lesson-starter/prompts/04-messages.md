# Listen to Stripe, not to the browser

> The buyer's internet can die one second after paying

Add an address for Stripe's messages. Check the signature on the raw body before you read anything.

When a message about a sale arrives, do not trust what it contains. Ask Stripe for the sale as it is now, work out if the video may be open, and save the answer. Use one function for all of it: payment, late bank payment, refund, dispute, dispute won or lost.

- A payment can be "complete" and still unpaid. Look at `payment_status`.
- The same message can come twice, and an old one can come after a new one. Look at one sale at a time.
- Send one mail with the way back in, once.

Prove it: send each message twice and in the wrong order, and compare our list with Stripe's after every step.
