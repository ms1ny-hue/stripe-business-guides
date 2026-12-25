"""The job that makes the list. Run it once a day for this month, and once on the 3rd for the month that is over:

    python nightly.py 2026-11 --environment production --csv out/2026-11.csv

It reads from Langfuse and Stripe, and changes nothing there. The usage for a Stripe meter is a separate step: --send-day.
"""
import argparse
import os
import sys
from pathlib import Path

from langfuse import Langfuse

from margin.guard import Guard
from margin.langfuse_costs import read_costs
from margin.meter import send_day
from margin.money import month_range
from margin.report import compare, problems, text, write_csv
from margin.stripe_money import read_money, sandbox_client


def main(argv=None) -> int:
    ask = argparse.ArgumentParser(description="Which customers cost more than they pay?")
    ask.add_argument("month", nargs="?", help="for example 2026-11 (UTC)")
    ask.add_argument("--environment", help="only this Langfuse environment, for example production")
    ask.add_argument("--exact", action="store_true", help="read every single call: slower, never counts one twice")
    ask.add_argument("--csv", type=Path)
    ask.add_argument("--records", default="margin.db", help="the small database of the limit check")
    ask.add_argument("--send-day", metavar="2026-11-30", help="send that day's answers to a Stripe meter in your sandbox")
    say = ask.parse_args(argv)
    if say.send_day:
        for line in send_day(sandbox_client(os.environ["STRIPE_METER_KEY"]), Guard(say.records), say.send_day):
            print("sent", line)
        return 0
    if not say.month:
        ask.error("name a month")
    start, end = month_range(say.month)
    costs = read_costs(Langfuse(), start, end, say.environment, exact=say.exact)
    money = read_money(sandbox_client(os.environ["STRIPE_API_KEY"]), int(start.timestamp()), int(end.timestamp()))
    own = Guard(say.records).by_customer(say.month) if Path(say.records).exists() else None
    rows = compare(costs, money)
    print(text(rows, costs, money))
    for problem in (wrong := problems(costs, money, own)):
        print("CHECK FIRST:", problem)
    if say.csv:
        say.csv.parent.mkdir(parents=True, exist_ok=True)
        write_csv(say.csv, rows)
    return 1 if wrong else 0  # a scheduler sees the 1 and can tell someone


if __name__ == "__main__":
    sys.exit(main())
