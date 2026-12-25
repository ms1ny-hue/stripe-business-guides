# Stop for a person

> Wait for days, survive a restart, accept only a real yes

Put the steps into a LangGraph graph (check the current docs first): gather, draft, ask a person, then send or give back. Use `interrupt()` for the question and a saver that writes to disk.

- The node with `interrupt()` does nothing else. LangGraph runs it again from the top when the answer comes. Write a test that shows a counter above `interrupt()` going up twice, so that the next developer sees why.
- Show the person everything that would be sent, the amount, the deadline and the advice.
- Make one short code (a hash) from all of it. The yes must carry that code and a name. A yes with an old code asks again.
- Only this answer may lead to the steps that send or give back.

Prove it: start a case, stop the process, start a new one, and answer there. Then send an empty answer, a wrong code and a made-up word, and show that it still waits.
