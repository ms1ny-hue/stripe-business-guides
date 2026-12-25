# Find the moment an order can get lost

> Look first. Changes nothing

Read our code and do not change anything yet. Find every place where a customer who has paid gets what they paid for: an email, an account, a ticket, a shipment, a license.

For each place, tell me in plain words:
1. What starts it: the thank-you page, a message from the payment company, a person, or a timer?
2. Where is it written down that this order is still open? Name the table or file. "In memory" counts as nowhere.
3. What happens if our program stops one second before it, during it, and one second after it?
4. What happens if it runs twice?
5. Who finds out if it fails, and how soon?

End with a table: place, can lose an order (yes or no, with the line of code), can deliver twice, can deliver without payment. Say what you could not see in the code. Do not guess.
