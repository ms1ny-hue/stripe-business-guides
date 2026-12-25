# Write the ten pretend sales

> Tests that start where a customer starts

Write a rehearsal: ten pretend sales that run against a started copy of our shop, from the outside. Each one starts at the page where customers start, finds the button and presses it. None of them calls internal functions or writes to the database.

1. The front page opens.
2. The Buy button leads to a payment page.
3. The payment page asks for the right amount, in the right currency.
4. A paid order is delivered exactly once.
5. The customer comes back to a page that works.
6. A declined card delivers nothing, and a second card then works.
7. A customer who walks away gets nothing.
8. The same "paid" message, sent twice, delivers once.
9. A forged "paid" message without a valid signature is refused.
10. A refund sends back the right amount.

Each sale stands on its own, and one failure does not stop the others. When one fails, print what a customer would see, not only an error code. End with exit code 1 if any failed.

Prove it: break the shop once for each sale, show that the right sale fails, and put the code back. Show me the table.
