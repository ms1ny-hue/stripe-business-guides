# Stop second deliveries

> One label per order, the same on every try

A worker can deliver an order and then crash before it writes that down. On the next try the customer would get it twice. Close this gap for each way we deliver.

For each one, find out from its official documentation whether it accepts an idempotency key or an order number of ours that must be unique. Give me the link.
- If it does, send the same value on every try, made from the checkout ID. Not a random one.
- If it does not, look up our order number there before each try.
- If neither is possible, tell me so. Then ask me which mistake is cheaper for this product: once too often, or not at all.

Test it: let the delivery side do its work, then kill our worker before it can save the result. Start it again and count what the customer got.
