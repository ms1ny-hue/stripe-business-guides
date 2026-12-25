# Get the prices right

> A missing price counts as zero, and nobody tells you.

Check that every model we use has the right price, in our own code and in Langfuse.

- Take the prices from the AI company's own price page. Give me the link and today's date for each. Do not use prices from memory.
- Cover every kind of token that we use: input, output, cached input, writing to the cache, images, sound.
- Put them in one file in our code. A model or a kind of token without a price must be an error, not 0.
- Set the same prices in Langfuse. New prices there count only for later calls, so tell me from which day our numbers are right.

Done means: a test with one million tokens of each kind gives exactly the price on the page; a test with an unknown model fails with a clear message; and a query on Langfuse for calls with tokens but no cost, over the last seven days, comes back empty. Show me the result.
