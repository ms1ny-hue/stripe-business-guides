# Find every AI call

> The list that everything else needs. Changes nothing.

Read this code base and change nothing yet.

List every place that calls an AI model, including background jobs, retries, tools that call a model themselves, embeddings, image and speech calls. For each one, tell me:
1. The file and line, the model, and whether the answer goes to a paying customer, to us, or to a free visitor.
2. Which customer it is for, and whether the Stripe customer ID (cus_...) is known at that point. If not, where is it known?
3. What we send with each call: fixed instructions, earlier messages, documents. Which of these grow over time?
4. Which token counts come back, and what we do with them today.

End with a table, the most expensive-looking calls first, and with the calls that nobody could bill to a customer today.

Done means: searching the code for each AI library and each model name finds no call that is missing from your table. Show me those searches.
