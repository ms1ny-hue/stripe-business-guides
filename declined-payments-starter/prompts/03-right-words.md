# Say the right thing for each refusal

> and never say too much

Change what our customers see when a card is refused.

Read https://docs.stripe.com/declines/codes first, then sort every code into four groups:
- try again later (for example processing_error)
- ask the customer (for example expired_card, incorrect_cvc, generic_decline)
- do not retry this card (for example lost_card, stolen_card, fraudulent)
- our side (for example authentication_required when our page never showed the bank's approval step)

Write one short, polite sentence per case. For lost_card, stolen_card, pickup_card, fraudulent and our own block list, show exactly the same words as for generic_decline. Always offer another way to pay.

Prove it: a test for every code on the page; a test that no message contains the words lost, stolen, fraud or blocked; and a screenshot of the page after each of Stripe's test cards for declines, in a sandbox.
