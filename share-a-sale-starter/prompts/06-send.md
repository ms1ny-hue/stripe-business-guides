# Send the shares, once, when the work is done

> No share for unpaid, unfinished or disputed orders

Send each seller their share with a transfer.

A share may go out only when all of these are true: the customer's money is confirmed, somebody marked the work as done, and nobody disputes the payment.

- Give each transfer the charge as `source_transaction`, so that Stripe moves it when that money has arrived.
- Claim the row in our book before the call, so that two workers cannot send the same share. Use an idempotency key, which makes Stripe do a repeated call only once.
- If the line goes dead, do not guess. Ask Stripe for the transfers of this order before you try again.
- If Stripe refuses, keep the share as waiting, save the reason, and use a new key for the next try.

Prove it: two workers at the same moment, a crash between the call and our own save, and a seller whose account is closed. Show that nobody is paid twice and nobody is forgotten.
