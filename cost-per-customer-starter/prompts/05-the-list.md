# Make the list

> Both sides next to each other, with reasons not to trust it yet.

Join the AI cost per customer with the money received per customer, for one month.

- Show: customer ID, received, AI cost, what is left, and one flag: costs more than they pay, uses AI without a payment, close to the line (AI cost is half of what they pay or more), fine, pays but does not use it. The biggest loss comes first.
- Before the list, print every reason not to trust it yet: AI cost without a customer ID; models without a price; customers that do not add up to the whole; our own records and Langfuse more than 2% apart; no customer on both lists.
- Langfuse returns at most 1,000 customers in one answer. If we have more, read the calls page by page, each call once.
- Run it every night for this month, and again on the 3rd for the month that is over. If a check fails, the job must fail visibly.

Do not send this list anywhere. It shows what each customer pays.

Done means: I can take the first customer on the list and find the same two numbers by hand, in Langfuse and in Stripe. Show me how.
