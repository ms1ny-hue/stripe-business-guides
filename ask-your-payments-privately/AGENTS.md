# For AI coding tools that work on this folder
- The model never calculates and never chooses a customer. `ask/facts.py` counts, `ask/run.py` finds the customer.
- The model never gets text that customers wrote: no names, emails, IDs or descriptions. A test checks this for every question.
- A new question needs: a function in `ask/facts.py` that lists every number it uses, an entry in `QUESTIONS`, a test against numbers worked out by hand, and new lines in `bench/questions.json`.
- Do not loosen `ask/guard.py`, `ask/local.py` or `ask/watch.py` to make a test pass.
- `mask/mask.mjs` and the guard are also used on a web page. Keep `tests/guard_cases.json` as the shared list.
- Never add live keys. Never commit a real export. Everything in `data/` is made up by `data/make.py`.
- Before you say it is done: `python -m pytest` and `node --test mask/mask.test.mjs`.
