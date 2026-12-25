# Set the silence alarm

> For everything that a rehearsal cannot see

Add an alarm that tells us when nobody has paid for too long.

- Look at our paid orders of the last 60 days, by hour of the week. Work out how long a silence has to be before it is unusual, so that we get about one false alarm a month. Show me the numbers before you build anything.
- Leave out the hours when we are closed.
- Count paid orders from the payment company, not from our own database. If our own part is what broke, our database does not know.
- Send it to [WHO] by [CHANNEL]. Say when the last paid order came in, when the last update went live, and how to go back to the version from before.
- If we have too few orders for that, build a pretend sale in test mode every morning instead, and send an alarm if it fails.

Prove it: replay last month's orders with a gap of six hours cut into a busy day, and show when the alarm would have gone off.
