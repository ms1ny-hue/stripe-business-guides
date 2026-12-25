# Keep one clean record per attempt

> so that you can search it later

Save one record for every attempt to pay, whether it worked or not.

- The id is the id of the Stripe charge. The same message twice, or an older message after a newer one, must change nothing.
- Keep: time, amount, currency, status, decline reason, Stripe's advice code, whether Stripe blocked it, card country, brand, last four digits, expiry month and year, the card's fingerprint, whether the customer was there or we charged a saved card, and what it was for.
- Name and email only if our support team needs them to find a caller. Never a full card number, a security code, an address, a phone number or an IP address.
- Check the signature of every Stripe message against the raw body before you read it. If saving fails, answer with an error so that Stripe sends it again.

Prove it with tests: the same message three times gives one record; "pending" after "failed" leaves "failed"; four senders at once in random order end in the right state; a forged signature is refused; an unknown field is refused.
