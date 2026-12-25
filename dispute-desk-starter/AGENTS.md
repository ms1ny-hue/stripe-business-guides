# For AI coding tools

- Run `python -m pytest -q` before and after every change. All tests pass without a key or a network.
- Sending and giving back happen only in the nodes `send` and `close` in `desk/graph.py`. Only an answer from a person leads there. Never call Stripe from the letter, the rules or the gather step.
- Nothing may stand above `interrupt()` in `ask_person`. The node runs again from the top when the answer comes.
- The seal covers everything that would be sent. New data that is sent must go into `facts` or the letter, so that the seal changes with it.
- The model gets facts and returns text. Do not give it tools, keys or the decision.
- Live Stripe keys stay refused. Do not add real names, files or keys to `samples/`.
