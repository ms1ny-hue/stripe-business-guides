"""Every morning: which deposits should be at the bank, what is in them, and what is left over?"""
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task
from airflow.timetables.trigger import CronTriggerTimetable

from deposit_check.settings import uses_sample

ZONE = "America/New_York"


def tools():
    """Opened inside a task, never while Airflow reads this file."""
    from deposit_check.ledger import Ledger
    from deposit_check.settings import files
    from deposit_check.stripe_source import source_from_env
    f = files()
    return f, source_from_env(f["stripe"]), Ledger(f["ledger"])


def run_day(context):
    """The day this run is for. Not today's date: a run that catches up on last Tuesday must act like last Tuesday."""
    return context["logical_date"].in_timezone(ZONE).date()


def tell_someone(context):
    """The watcher needs a watcher: a job that stopped looks just like a job with nothing to say."""
    from deposit_check.job import to_file
    from deposit_check.settings import files
    to_file(files()["alerts"])(f"The deposit check itself failed: {context['dag_run'].run_id}. Open Airflow.")


# [guide:dag]
@dag(
    schedule=CronTriggerTimetable("0 9 * * *", timezone=ZONE),
    start_date=pendulum.datetime(2026, 12, 7, tz=ZONE),
    end_date=pendulum.datetime(2026, 12, 24, 23, tz=ZONE) if uses_sample() else None,
    catchup=True,            # after a day off, Airflow runs every missed day, oldest first
    max_active_runs=1,       # one day at a time
    default_args={"retries": 3, "retry_delay": timedelta(minutes=20)},
    on_failure_callback=tell_someone,
    tags=["money"],
)
def deposit_check():
    @task
    def find(**context):
        from deposit_check.job import find_payouts
        _, stripe, _ = tools()
        return find_payouts(stripe, run_day(context))

    @task(max_active_tis_per_dag=1)
    def explain(payout_id, **context):
        from deposit_check.job import explain_payout
        _, stripe, ledger = tools()
        print(explain_payout(stripe, ledger, payout_id, run_day(context)))

    @task(trigger_rule="none_failed")  # on days without a payout, still look for late ones
    def compare_with_bank(**context):
        from deposit_check.job import check_failed, check_orders, match_bank, read_bank
        files, stripe, ledger = tools()
        day = run_day(context)
        check_failed(stripe, ledger, day)
        read_bank(ledger, files["bank"], day)
        match_bank(ledger, day)
        check_orders(ledger, files["orders"], day)

    @task
    def tell():
        from deposit_check.job import send_alerts, to_file
        files, _, ledger = tools()
        return send_alerts(ledger, to_file(files["alerts"]))

    explain.expand(payout_id=find()) >> compare_with_bank() >> tell()
# [/guide:dag]


deposit_check()
