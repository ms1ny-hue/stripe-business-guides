# Check the limit before each call

> Works when other tools are down, and when fifty calls come at once.

Add a monthly AI limit per customer. Check it before each AI call, not after.

- Use our own database, not Langfuse. A tool that watches can be late or down.
- Before the call, reserve the most that this call can cost. After the answer, replace it with the real cost. If the call fails, give it back.
- From 80% of the limit, use the cheaper model. At 100%, stop, with a friendly message that says when it starts again and whom to ask.
- Each customer can have their own limit. The default is in our settings.
- Tell the customer at 80%, not only at 100%.

Done means these tests pass: fifty calls at the same moment never go over the limit; a failed call costs nothing; a new month starts at zero; one customer's limit does not touch another's; everything works with Langfuse switched off.
