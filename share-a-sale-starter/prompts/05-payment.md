# Take the payment

> One checkout, and the order number on everything

Add the payment with Stripe Checkout, for the setup that we chose.

- The server works out the price and the shares from our own database. The browser sends only what the customer picked.
- Put our order number on the checkout and on the payment, so that every later message can be matched to an order.
- Write the order and its shares in our book before the customer goes to Stripe.
- Take Stripe's message at one address. Check the signature on the raw bytes before anything else, and refuse what does not fit.
- An order counts as paid only when `payment_status` is `paid`. For a bank payment that comes days later, with another message.

Prove it: send a message with a wrong signature, the same real message three times, and a bank payment that is still processing. Show the book after each.
