# Write down each call

> Customer, model and counts, without the customer's words.

Make every AI call leave a record in Langfuse. First read the current Langfuse docs for our language and SDK version: do not write the calls from memory.

Rules:
- The user ID is the Stripe customer ID (cus_...). Never a name, an email address or our internal number.
- Set it at the start of the request, so that every step inside it carries it.
- Record the model name that the AI company reports back, and the token counts from its answer. Keep cached tokens apart from other input tokens. If the AI company counts cached tokens inside the input, subtract them.
- Do not send the customer's words or the AI's answer. If we need them for quality work, ask me first.
- If Langfuse is down or slow, our customer must not notice.
- A call for which no customer is known is still recorded, with the reason, for example 'free trial' or 'our own test'.

Done means these tests pass: a call without a customer ID fails in development; the record holds no text of the conversation; with Langfuse switched off, the answer comes just as fast; a call with cached tokens gets the same cost as in the AI company's own price example.
