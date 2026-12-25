# Make the thank-you page honest

> It shows the state. It does not decide it

Change the page that customers see after paying.

- It gets the checkout ID from the address. It looks the ID up at the payment company, and writes the order down in the same way as the message does, if it is new. An unknown ID gets a "not found" page and nothing else.
- It never delivers anything itself, and it never says "paid" because somebody opened it.
- It shows one of these, from our own table: ready, getting your order ready, the payment is not here yet, this payment did not go through. If the order is not ready, the page looks again by itself.
- It shows no email address or other personal detail, because anyone with the address can open it.

Test: open it before the message arrives, after it, twice, with a made-up ID, and with a checkout that is not paid yet and gets paid later. In the last case the customer must still get the order in the end.
