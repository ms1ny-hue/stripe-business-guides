# Build the worker that delivers

> Tries again, survives a crash, asks for a person

Add a worker, a separate process that takes open orders from our table and delivers them.

- It takes one order at a time with a claim that only one worker can win, and that runs out after a minute if the worker dies.
- Before it delivers, it asks the payment company for this checkout again. It delivers only if it is paid, and not fully refunded. If the money is still on its way, it waits for the next message and also looks again every few hours.
- After a failure it tries again: after 5 seconds, then 10, 20, and so on, up to an hour. After 12 tries the order gets the state "needs a person" and somebody is told.
- One strange order must not stop the others.

Prove it with tests: stop the worker with a hard kill during a delivery and start it again, and the customer gets the order. Run four workers on 30 orders, and each is delivered once. Make the delivery side fail twice, and the third try works.
