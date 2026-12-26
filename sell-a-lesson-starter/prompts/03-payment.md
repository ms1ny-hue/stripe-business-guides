# Take the payment

> Stripe's own page, so no card number ever touches your site

Add a Buy button that opens Stripe's hosted payment page (Checkout, `mode: payment`). Use a sandbox key, and read it from the environment.

- Take the price from our own list on the server, never from the page.
- Write the lesson's id into the session's metadata.
- Give the buyer's browser a random secret in an HttpOnly cookie, and write only its hash into the metadata. Later, only this browser may collect the sale on the thank-you page.
- The address after the payment contains `{CHECKOUT_SESSION_ID}`.

Prove it: pay with Stripe's test card, press Back in the middle, and press Buy twice.
