# Compare with the payment company every night

> Finds the orders that nobody told you about

Add a job that runs every night and compares two lists: checkouts that were completed at the payment company in the last 7 days, and orders in our table.

- Read every page of the list, not only the first one.
- Any checkout that we do not have goes into our table as a new order. The normal worker takes it from there.
- Send me one short message each morning, also when there is nothing: orders found, orders that need a person, orders open for more than ten minutes. If the job itself did not run, I want to know that too.
- Do not rely on the payment company's messages for this. They are the thing that may be missing.

Run it twice in a row in a test: the second run must find nothing. Put three missing orders behind more than one page of others and show that all three are found.
