# Deposit check

Every morning: which Stripe deposits should be at the bank, what is in them, and what is left over?

It takes each payout apart to the cent, finds it in your bank file, looks for orders that your shop calls paid but that nobody paid for, and tells you only what a person must look at.

Reference code for a Stripe sandbox. Not a finished product, and not accounting advice.

## Try it, with no account and no key

```
python run_once.py --sample
```

This plays 18 days of a made-up bicycle shop. It ends in three messages: a dispute, an order that was never paid, and a deposit that did not arrive. You need Python 3.11 or newer and nothing else.

## Run it in Airflow

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-$(python -c 'import sys; print("%d.%d" % sys.version_info[:2])').txt"
python -m pytest
export AIRFLOW_HOME="$PWD/.airflow" AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags" AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone
```

Open http://localhost:8080. The password is in the first lines of the output. Switch on `deposit_check`. Airflow runs December 7 to 24, 2026, one day after the other. The messages are in `data/alerts.txt`.

`airflow standalone` is for trying things out. The Airflow project says not to use it in production.

## Use a timer instead of Airflow

```
0 9 * * *  cd /path/to/this && python run_once.py
```

The same rules, one line. It looks back three days, so one bad night repairs itself. After a longer break, run each missed day by hand: `python run_once.py 2026-12-15`.

## Your own data

Copy `.env.example`, fill it in, and load it before you start. Nothing reads `.env` by itself.

| File | Columns |
| --- | --- |
| Bank | `date` (2026-12-15), `description`, `amount` (2829.08), `reference` |
| Orders | `order`, `date`, `amount`, `status` (`paid` or anything else), `payment_id` (the charge ID, `ch_...` or `py_...`, as in the balance transaction's `source`) |

Then set three numbers in `dags/deposit_check/job.py`. `ORDER_GRACE_DAYS` must be longer than your payout schedule plus the days until a sale is ready: about 14 for weekly payouts, about 40 for monthly ones.

Change `to_file` in the same place to send the messages by email or chat.

## What is in here

| Path | What it does |
| --- | --- |
| `dags/deposit_check/explain.py` | Takes a payout apart. Whole cents only |
| `dags/deposit_check/job.py` | The steps of one day |
| `dags/deposit_check/ledger.py` | What it remembers, in one SQLite file |
| `dags/deposit_check/stripe_source.py` | The sample, or a Stripe sandbox. It only reads |
| `dags/deposit_check/dates.py` | Business days and US bank holidays |
| `dags/deposit_check_dag.py` | The Airflow job |
| `run_once.py` | The same job without Airflow |
| `prompts/` | Seven prompts to build this into your own code |

## Limits

- Automatic payouts only. Stripe cannot list what is in a manual or an instant payout.
- One Stripe account, currencies with cents, US bank holidays.
- SQLite is fine for one machine. Use your own database for several workers.
- After a crash, a message can go out twice. None gets lost.
- Never tried with a real Stripe account or a real bank file. Compare the first weeks by hand.

Written by Michael Stanat. MIT license. Independent: neither Stripe nor the Airflow project wrote or approved it.
