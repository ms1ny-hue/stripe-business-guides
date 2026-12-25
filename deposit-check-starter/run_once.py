"""The same check without Airflow, for one shop and a cron line.

python run_once.py              checks today
python run_once.py 2026-12-15   checks one day
python run_once.py --sample     plays the sample from December 7 to 24, 2026
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "dags"))
from deposit_check import job  # noqa: E402
from deposit_check.ledger import Ledger  # noqa: E402
from deposit_check.settings import files  # noqa: E402
from deposit_check.stripe_source import source_from_env  # noqa: E402


def check(day, f, source, ledger, send):
    late, known = [], {r["id"] for r in ledger.rows("select id from payout")}
    for payout_id in job.find_payouts(source, day):
        try:
            text = job.explain_payout(source, ledger, payout_id, day)
            if payout_id not in known:
                print(text)
        except job.NotReady as e:
            late.append(str(e))  # the next run looks back and picks it up
    job.check_failed(source, ledger, day)
    job.read_bank(ledger, f["bank"], day)
    job.match_bank(ledger, day)
    job.check_orders(ledger, f["orders"], day)
    return job.send_alerts(ledger, send), late


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    f = files()
    source, ledger = source_from_env(f["stripe"]), Ledger(f["ledger"])
    days = [date(2026, 12, 7) + timedelta(days=i) for i in range(18)] if arg == "--sample" else [date.fromisoformat(arg)]
    for day in days:
        check(day, f, source, ledger, job.to_file(f["alerts"]))
