# Find out what we already know about failed payments

> read only, changes nothing

Read our code and tell me what happens today when a card payment fails. Change nothing.

Find and list, with file and line:
1. Every place where we create, confirm or retry a payment. For each: is the customer there, or do we charge a saved card?
2. What we do with a refusal. Do we keep Stripe's decline code (`outcome.reason`, `decline_code`) and its `advice_code`, or do we throw them away?
3. The exact words that the customer sees for each kind of refusal.
4. Every automatic retry: how many times, how far apart, and what makes it stop.
5. Whether our payment page can show the bank's own approval step (3D Secure).

Then list the gaps, worst first, each with what it can cost us. If you cannot find something, say so. Do not guess.
