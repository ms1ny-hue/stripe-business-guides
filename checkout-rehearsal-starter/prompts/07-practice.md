# Practice the bad day

> Fifteen minutes, once every three months

Help me run a practice drill for a broken checkout. Use our test copy, never the live shop.

1. Pick one realistic break in our code that our tests should notice, and one that they may not. Do not tell me which files.
2. Put the first one in and run our release command. Did it stop?
3. Put the second one on the test copy. Start a clock. Give me only what a customer would tell us, for example "I paid and nothing came".
4. I look for it with our logs and the payment company's test dashboard. Give me a hint when I ask.
5. Go back to the version from before. Stop the clock.
6. Find the pretend customers who paid and got nothing, and list them.

At the end, write half a page: how long each step took, what we could not see, and the one change that would have saved the most time. Then remove both breaks and show that the code is as it was.
