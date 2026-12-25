# Write the order down before you say thanks

> The most important change

Change how we take the payment company's message about a finished checkout.

- Check the signature on the raw, unchanged bytes of the request, with the payment company's own package. Refuse anything else with status 400.
- Insert one row per checkout into a table in our database, with the checkout ID as its unique key and the state "to do". If the row exists already, do nothing.
- Only when that row is saved, answer with status 200. If saving fails, answer with an error, so that the message comes again.
- Do no other work in this request: no email, no call to another service.

Do not use an in-memory queue or a "run after the response" helper for the delivery itself. Use our own database and naming. Then write tests for: a good message, a forged one, one changed byte, a message older than five minutes, the same message 20 times at once (one row), and a database that is down (no 200). Show me the test output.
