# Find what could break without anyone noticing

> A list of weak spots, and no changes yet

Read this project and do not change anything yet. I want to know how an update could stop customers from paying without us noticing.

1. Follow one sale from the product page to the delivered order. List each step with its file and line: the button, the request to the payment company, the payment page, the message that says "paid", the delivery, the page the customer comes back to.
2. For each step, write how it could break after an update, what the customer would see, and which test we have today that would notice it. If there is none, write "none".
3. List every setting and key that the sale needs. Say what happens when each one is missing: does the program stop at the start, or only when somebody buys?
4. List everything that differs between a developer's computer and the live server: language version, libraries, system, database, settings, addresses.

Give me one table, the worst gap first. Do not print any key.
