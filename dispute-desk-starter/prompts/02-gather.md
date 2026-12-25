# Gather the proof

> One function: a dispute goes in, the proof that answers it comes out

Write one function that takes a Stripe dispute ID and returns the proof that we hold. Use our own orders, delivery, messages and logs. Read only.

Rules:
- Get the dispute from Stripe by its ID. Do not trust the amount or the reason from anywhere else.
- Return only what answers this reason. Check docs.stripe.com/disputes/categories for the reason and for what we sell, and name the Stripe evidence field for each piece.
- Leave out what we do not have. Never fill a gap with a guess. List the missing pieces separately.
- One piece per Stripe field. If there are two, say so. Files: PDF, JPEG or PNG, 4.5 MB together.
- If our own records show that the customer is right (broken item, late refund, canceled in time), say it at the top.

Tests: one complete order, one with half the proof, one where the customer is right, one unknown order. Use made-up data. Show me the output for the first one.
