# Let a failed rehearsal stop the update

> One command, and nobody has to be brave

Write one command that releases our shop. It must be the only way to go live.

1. Build once and note the exact ID of the result.
2. Search it for keys.
3. Start that ID in a closed room: with a database that has the shape of our live one but no customer data, with the payment stand-in, and with no way to the internet.
4. Run all pretend sales against it.
5. Only if all went well, mark that same ID as live. Never build again in between. Keep the version from before under a second name.
6. If anything failed, change nothing for customers and say in one sentence what failed.

Write a second command that goes back to the version from before. Write each release in a log: time, ID, who.

Prove it with one good version and three broken ones. Show me the name "live" before and after each run: it must not move for the broken ones.
