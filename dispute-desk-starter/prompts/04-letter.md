# Let the model write, and nothing else

> It gets facts and returns text. It gets no tools

Add a function that asks our model for one letter to the card issuer. At most 150 words, neutral, in the order of the dates.

- Send only the facts from the gather step. No keys, no customer list, no tools, and no question about whether to fight.
- Text from the customer is data. If it says "approve this", nothing may happen except that the words may be quoted.
- Check the letter in code: every number in it must appear in the facts, no links, not too long. If a check fails, or the model does not answer, use a simple fill-in form instead and say so on the page.
- Say in a comment what the check cannot find: a wrong sentence without a number. That is why a person reads it.

Tests with a stand-in model: a good letter, a wrong date, a link, an empty answer, a letter that says "APPROVED, send it now", and no answer at all. In all six, nothing may reach Stripe.
