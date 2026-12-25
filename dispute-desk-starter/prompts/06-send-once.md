# Send once, or not at all

> You get one answer per dispute. A crash must not waste it

Write the step that sends the answer to Stripe. It runs only after a person's yes.

Before sending, get the dispute from Stripe again and stop if:
- it already has an answer. If it is ours, treat it as done. If not, say that someone answered elsewhere;
- its status is not `needs_response` or `warning_needs_response`;
- the deadline has passed;
- the amount or any file differs from what the person approved. Then ask again.

Send with an idempotency key made from the dispute ID and the approved code, and store that code in the dispute's metadata in the same call. Then a restart can recognize our own answer.

Tests: kill the process right before the call and right after it, start again, and count the calls. It must be one, both times. Then let ten processes say yes at the same moment: one again. Use a stand-in or a sandbox, never a live key.
