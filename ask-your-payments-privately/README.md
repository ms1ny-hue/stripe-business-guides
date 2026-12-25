# Ask your payments, privately

Ask "Was Maria Lopez charged twice?" or "Who still owes us money?" in plain words. A program counts. A small AI on your own computer sorts the question and writes one sentence. Every number in that sentence is checked against what the program counted.

Reference code for the guide "Can AI read your payments without sending them out?" on agenticfinancehq.com. By Michael Stanat. MIT license. Not a finished product, and not legal advice.

## Try it now: no AI, no account, no key

You need Python 3.11 or newer.

```
python -m ask --practice "Was Maria Lopez charged twice?"
python -m ask --practice "Who still owes us money?"
python -m ask --practice "Which payments failed this month?"
```

All people and payments in `data/` are made up. `--practice` uses simple word rules in place of a model.

## With a real model on your own computer

1. Install Ollama from ollama.com.
2. Switch its cloud features off, and start it: `OLLAMA_NO_CLOUD=1 ollama serve`. If Ollama already runs as an app, put `"disable_ollama_cloud": true` in `~/.ollama/server.json` and restart it.
3. `ollama pull qwen3:4b-instruct` (about 2.5 GB)
4. `pip install -r requirements.txt`
5. `python -m ask "Was Maria Lopez charged twice?"`

Too slow? Try `--facts-only`: the AI only sorts the question. Another model: `--model NAME`, or set `ASK_MODEL`.

## On a network with no way out

```
docker compose --profile setup run --rm get-model
docker compose run --rm ask "Was Maria Lopez charged twice?"
```

The first line needs the internet once, to download the model. After that, neither container can reach anything outside.

## With your own payments

`python -m ask --payments my-payments.csv --invoices my-invoices.csv "..."`

- Payments need the columns id, Created date (UTC), Amount, Status and Customer Name. Better with Customer Email, Amount Refunded, Refunded date (UTC), Currency and Decline Reason. If your export uses other names, add them in `ask/load.py`.
- Open invoices need id, Customer Name, Amount Due and Due Date.
- US dollars only. The program stops at another currency.
- Without an email column, questions about one customer cannot tell two people apart, and will not find anyone.

Or read a Stripe sandbox: `pip install -r requirements-extra.txt`, set `STRIPE_READ_KEY` to a restricted key that starts with `rk_test_` (Read on Charges and Invoices, None on the rest) and add `--stripe`. Live keys are refused.

## What is where

| File | Job |
| --- | --- |
| `ask/facts.py` | Counts. No AI. Six questions |
| `ask/run.py` | One question from start to finish |
| `ask/guard.py` | Checks every number in the sentence |
| `ask/local.py` | Talks to Ollama on this computer only |
| `ask/watch.py` | Stops connections that leave this computer |
| `mask/` | Masks a text or table before you paste it anywhere. `node mask/cli.mjs file.txt --names "Maria Lopez"` |
| `bench/` | Measures a model on this computer. `python bench/bench.py qwen3:4b-instruct` |
| `prompts/` | Eight prompts to build the same into your own code |

## What it does not do

- The number check cannot see a wrong word. "We returned the money" has no number in it. Read the facts under the sentence.
- `ask/watch.py` watches this Python program. It does not watch Ollama or anything else on your computer. For that, use the closed network.
- It has no sign-in. Anyone who can use this computer can ask.
- It keeps no history. Your terminal, Ollama's own command line and your backups might.

## Tests

```
pip install -r requirements.txt -r requirements-extra.txt
python -m pytest
node --test mask/mask.test.mjs
```
