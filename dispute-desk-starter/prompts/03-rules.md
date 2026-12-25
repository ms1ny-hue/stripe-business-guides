# Fight or give back, in code

> Fixed rules that anyone can read, with no model

Write the advice as plain code, not as a question to a model.

Input: amount, reason, the proof we found, whether our records say that the customer is right, minutes of work, cost per hour.
Fees: put the dispute fee and the fee for answering by hand in settings. Look up ours on stripe.com/pricing or in our contract. The first fee is gone either way, so it is not part of the decision.

Rules, in this order:
1. The customer is right: give the money back.
2. Needed chance = (fee for answering + cost of our time) / (amount + fee for answering). Above a limit that I set (start with 60%): give it back.
3. No piece of proof answers this claim directly: give it back.
4. Direct proof and at least three pieces in all: fight. Fewer: say what is missing.

Return the advice and one sentence that says why. Write a table test with at least ten cases, with one on each side of every limit. Then break one rule on purpose and show me that a test fails.
