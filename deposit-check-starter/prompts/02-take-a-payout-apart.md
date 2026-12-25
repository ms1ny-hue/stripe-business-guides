# Take one payout apart, to the cent

> The heart of it. One function and its tests.

Write one function that takes a Stripe payout and its balance transactions, and says what is in the payout. No network inside the function.

Rules:
- Whole cents, as integers. No floats.
- Group by `reporting_category`, not by `type`. Groups: sales, card fees, refunds, disputes, dispute fees, other Stripe fees, held back.
- The `fee` of a dispute is a dispute fee, not a card fee.
- Skip the line whose category is `payout`. Stripe lists the payout among its own lines.
- A category that you do not know keeps its own name in the result. Do not put it into another group.
- Return `unexplained` = payout amount minus everything explained. Never hide it.
- Refuse to add up two currencies.

Tests, with made-up data: a normal payout with sales, a refund and a dispute; one line missing; an unknown category; money held back and later released; a second currency; a payout with only refunds, so the amount is negative.

Done when: all tests pass, and when you delete the rule about the `payout` line, a test fails.
