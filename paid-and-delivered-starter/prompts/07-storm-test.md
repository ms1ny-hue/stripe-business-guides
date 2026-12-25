# Try to lose an order

> The proof, in our own test setup

Write a test that runs our shop, worker and database as real processes, with test keys or a stand-in for the payment company. No live keys and no real customers.

Run these storms, one at a time, and count what the customer got:
1. Everything goes well.
2. The customer closes the tab after paying.
3. The message comes twice and the thank-you page is opened twice.
4. The delivery side is down for the first try.
5. Our program is killed during the delivery.
6. Our program is killed right after the delivery.
7. The message never comes. Then the nightly check runs.
8. Somebody sends a forged message.
9. A slow bank payment fails after two days.

Expected: exactly one delivery in 1 to 7, none in 8 and 9. Then remove one safety rule at a time and tell me which storm fails. If none does, tell me which other rule covers for it. At least the rules for repeats, unpaid orders and lost messages must make a storm fail. A test that cannot fail proves nothing. Report what you did not test.
