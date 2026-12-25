# Let customers approve a payment at their bank

> the refusal that is on your side

Check that customers can finish a payment when their bank wants an approval first (3D Secure).

- On our payment page: after we confirm a payment, handle the state `requires_action`, and let Stripe's own library show the bank's step. Do not send the payment again without it.
- For saved cards: when a charge comes back with authentication_required, keep the same payment open and send the customer a link to a page where they approve it.
- When the customer comes back, read the state from Stripe. Do not trust the address in the browser.

Prove it in a sandbox with Stripe's test cards that always ask for the approval step: approve once, refuse once, close the window once. Show me the final state in Stripe for each.
