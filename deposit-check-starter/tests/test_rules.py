import csv
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
import run_once
from deposit_check import job
from deposit_check.dates import add_business_days, bank_holidays
from deposit_check.explain import dollars, explain
from deposit_check.ledger import Ledger
from deposit_check.stripe_source import SampleStripe, SandboxStripe

SAMPLE = Path(__file__).resolve().parents[1] / "sample"
DAYS = [date(2026, 12, 7) + timedelta(days=i) for i in range(18)]


class World:
    """The sample, a fresh ledger, and a list of the alerts that went out."""

    def __init__(self, tmp_path):
        self.stripe, self.ledger, self.sent = SampleStripe(SAMPLE / "stripe.json"), Ledger(tmp_path / "ledger.db"), []
        self.files = {"bank": tmp_path / "bank.csv", "orders": tmp_path / "orders.csv"}
        for name, path in self.files.items():
            path.write_text((SAMPLE / f"{name}.csv").read_text())

    def run(self, *days):
        for day in days:
            run_once.check(day, self.files, self.stripe, self.ledger, self.sent.append)
        return self.sent

    def edit(self, name, change):
        with open(self.files[name], newline="") as f:
            rows = list(csv.DictReader(f))
        rows = change(rows) or rows
        with open(self.files[name], "w", newline="") as f:
            w = csv.DictWriter(f, rows[0].keys())
            w.writeheader()
            w.writerows(rows)

    def payout(self, day):
        return next(p for p in self.stripe.data["payouts"] if p["id"] == f"po_sample_{day}")


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def take_apart(world, day=14):
    payout = world.stripe.payout(f"po_sample_{day}")
    return payout, world.stripe.lines(payout["id"])


def test_the_sample_deposit_to_the_cent(world):
    e = explain(*take_apart(world))
    assert {k: e[k] for k in ("sales", "card_fees", "refunds", "disputes", "dispute_fees", "unexplained")} == {
        "sales": 323800, "card_fees": -9992, "refunds": -12900, "disputes": -16500, "dispute_fees": -1500, "unexplained": 0}


def test_the_page_uses_the_same_answer(world):
    assert json.loads((SAMPLE / "expected.json").read_text()) == explain(*take_apart(world))


def test_a_missing_line_is_not_explained_away(world):
    payout, lines = take_apart(world)
    assert explain(payout, lines[1:])["unexplained"] == lines[0]["net"]


def test_the_payout_itself_is_not_a_line(world):
    payout, lines = take_apart(world)
    assert any(x["reporting_category"] == "payout" for x in lines)
    assert explain(payout, [x for x in lines if x["reporting_category"] != "payout"]) == explain(payout, lines)


def test_a_kind_we_do_not_know_keeps_its_name(world):
    payout, lines = take_apart(world)
    lines.append({**lines[0], "id": "txn_new", "reporting_category": "something_new", "amount": -700, "fee": 0, "net": -700})
    e = explain({**payout, "amount": payout["amount"] - 700}, lines)
    assert e["other"] == {"something_new": -700} and e["unexplained"] == 0


def test_money_held_back_counts(world):
    payout, lines = take_apart(world)
    lines.append({**lines[0], "id": "txn_held", "reporting_category": "risk_reserved_funds", "amount": -10000, "fee": 0, "net": -10000})
    e = explain({**payout, "amount": payout["amount"] - 10000}, lines)
    assert e["held"] == -10000 and e["unexplained"] == 0


def test_other_currencies_are_not_added_up(world):
    payout, lines = take_apart(world)
    lines[0]["currency"] = "eur"
    e = explain(payout, lines)
    assert e["problems"] and e["unexplained"] == lines[0]["net"]
    with pytest.raises(ValueError):
        explain({**payout, "currency": "jpy"}, [])


def test_three_weeks_give_three_alerts(world):
    sent = world.run(*DAYS)
    assert len(sent) == 3
    assert sent[0].startswith("[2026-12-14] A customer disputed") and "Order #1046" in sent[1] and sent[2].startswith("[2026-12-24] po_sample_21")


def test_running_everything_twice_changes_nothing(world):
    def picture():
        return {t: world.ledger.rows(f"select * from {t} order by 1") for t in ("payout", "line", "bank_line", "alert")}
    world.run(*DAYS)
    before = picture()
    world.run(*DAYS)
    assert picture() == before and len(world.sent) == 3


def test_a_late_deposit_is_matched_without_an_alarm(world):
    world.run(*DAYS)
    assert not any("po_sample_14 " in x for x in world.sent)
    assert world.ledger.rows("select day from bank_line where payout_id = 'po_sample_14'") == [{"day": "2026-12-15"}]


def test_good_news_after_an_alarm(world):
    world.run(*DAYS)
    amount = dollars(world.payout(21)["amount"]).strip("$").replace(",", "")
    world.edit("bank", lambda rows: rows.append({"date": "2026-12-26", "description": "STRIPE TRANSFER", "amount": amount, "reference": ""}))
    world.run(date(2026, 12, 26), date(2026, 12, 27))
    assert [x for x in world.sent if "Good news" in x] == ["[2026-12-26] Good news: po_sample_21 reached the bank on 2026-12-26."]


def test_a_missed_day_repairs_itself(world):
    world.run(*[d for d in DAYS if d.day not in (14, 15)])
    assert len(world.sent) == 3


def test_one_bank_line_pays_for_one_payout(world):
    twin = {**world.payout(14), "id": "po_twin", "trace_id": None}
    world.stripe.data["payouts"].append(twin)
    world.stripe.data["lines"]["po_twin"] = [{**x, "id": x["id"] + "b"} for x in world.stripe.data["lines"]["po_sample_14"]]
    world.run(*DAYS)
    assert len(world.ledger.rows("select 1 from bank_line where payout_id in ('po_sample_14', 'po_twin')")) == 1
    assert sum("is not in the bank file" in x for x in world.sent) == 2


def test_two_bank_lines_that_look_alike_are_two_lines(world):
    world.edit("bank", lambda rows: [*rows, rows[-1]])
    world.run(*DAYS)
    assert len(world.ledger.rows("select 1 from bank_line where description = 'CASH DEPOSIT'")) == 2


def test_the_bank_shows_another_amount(world):
    world.edit("bank", lambda rows: rows[0].update(amount="560.46"))
    assert any("Stripe sent $566.46, the bank shows $560.46" in x for x in world.run(*DAYS))


def test_a_payout_that_fails_later(world):
    world.run(DAYS[0])
    world.payout(7)["status"] = "failed"
    assert any("failed. The money is back" in x for x in world.run(DAYS[1]))


def test_not_ready_yet_then_ready(world):
    world.payout(14)["reconciliation_status"] = "in_progress"
    world.run(date(2026, 12, 14))
    assert world.ledger.rows("select 1 from payout") == []
    world.payout(14)["reconciliation_status"] = "completed"
    world.run(date(2026, 12, 15))
    assert len(world.ledger.rows("select 1 from payout")) == 1


def test_a_manual_payout_goes_to_a_person(world):
    world.payout(14)["reconciliation_status"] = "not_applicable"
    assert any("Match it by hand" in x for x in world.run(*DAYS))


def test_orders_older_than_the_ledger_are_left_alone(world):
    world.edit("orders", lambda rows: rows.insert(0, {"order": "#1", "date": "2026-11-02", "amount": "5.00", "status": "paid", "payment_id": "ch_old"}))
    assert not any("#1 " in x for x in world.run(*DAYS))


def test_an_alert_is_not_lost_when_sending_fails(world):
    def broken(text):
        raise ConnectionError
    world.ledger.alert("x", DAYS[0], "hello")
    with pytest.raises(ConnectionError):
        job.send_alerts(world.ledger, broken)
    assert job.send_alerts(world.ledger, world.sent.append) == 1 and job.send_alerts(world.ledger, world.sent.append) == 0


def test_business_days():
    assert add_business_days(date(2026, 12, 24), 1) == date(2026, 12, 28)  # Christmas Day is a Friday
    assert add_business_days(date(2026, 12, 21), 3) == date(2026, 12, 24)
    assert add_business_days(date(2026, 12, 12), 0) == date(2026, 12, 14)
    assert date(2027, 7, 5) in bank_holidays(2027) and date(2026, 7, 3) not in bank_holidays(2026)
    assert sorted(bank_holidays(2026)) == [date(2026, *d) for d in [(1, 1), (1, 19), (2, 16), (5, 25), (6, 19), (7, 4), (9, 7), (10, 12), (11, 11), (11, 26), (12, 25)]]


def test_live_keys_are_refused():
    for key in ("sk_live_x", "rk_live_x", "", "pk_test_x"):
        with pytest.raises(ValueError):
            SandboxStripe(key)


def test_dollars():
    assert [dollars(x) for x in (0, 5, -5, 123456789, -12900)] == ["$0.00", "$0.05", "-$0.05", "$1,234,567.89", "-$129.00"]
