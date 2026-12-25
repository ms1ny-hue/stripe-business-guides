import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace as Obj

import pytest

from margin.customers import CUSTOMERS, chat_tokens
from margin.guard import Guard
from margin.langfuse_costs import Costs, read_costs
from margin.meter import AskAPerson, send_day
from margin.prices import cost_micros
from margin.report import compare, flag, problems, text, write_csv
from margin.stand_ins import FakeStripe
from margin.stripe_money import Money

CASES = json.loads((Path(__file__).parent.parent / "data" / "cases.json").read_text())


@pytest.mark.parametrize("case", CASES["flags"])
def test_the_page_and_the_code_use_the_same_rules(case):
    assert flag(case["cents"], case["micros"]) == case["flag"]


def test_the_page_and_the_code_count_the_same_tokens():
    by_id = {c["id"]: c for c in CUSTOMERS}
    for case in CASES["chats"]:
        c = by_id[case["id"]]
        assert chat_tokens(c, case["keep"]) == case["tokens"]
        assert c["chats"] * cost_micros("demo-large", case["tokens"]) == case["micros"]


def costs(**by):
    return Costs(by, total=sum(by.values()))


def test_the_biggest_loss_comes_first_and_missing_people_show_up():
    rows = compare(costs(cus_a=60_000_000, cus_free=1_000_000, cus_ok=5_000_000), Money({"cus_a": 4728, "cus_ok": 4728, "cus_quiet": 4728}))
    assert [(r.customer, r.flag) for r in rows] == [("cus_a", "loses"), ("cus_free", "no_payment"), ("cus_ok", "fine"), ("cus_quiet", "unused")]
    assert round(rows[0].left) == 4728 - 6000


def test_reasons_not_to_trust_the_list():
    good = costs(cus_a=1_000_000)
    assert problems(good, Money({"cus_a": 4728}), {"cus_a": 1_000_000}) == []
    bad = Costs({"cus_a": 1_000_000}, nobody=500_000, total=2_500_000, no_price={"new-model": 7})
    said = " ".join(problems(bad, Money({"dana@example.com": 4728}, currencies={"eur": 100}), {"cus_a": 9_000_000}))
    for part in ("new-model (7 calls)", "$0.50 of AI cost", "$1.00 less", "Our own records say $9.00", "EUR 1.00", "on both lists"):
        assert part in said


def test_csv_and_text(tmp_path):
    c, m = costs(cus_a=60_000_000), Money({"cus_a": 4728}, fees=-250)
    rows = compare(c, m)
    write_csv(tmp_path / "x.csv", rows)
    assert (tmp_path / "x.csv").read_text().splitlines()[1] == "cus_a,47.28,60.000000,-12.72,loses"
    assert "1 of them cost $12.72 more" in text(rows, c, m) and "-$2.50" in text(rows, c, m)


class FakeLangfuse:
    """Answers with rows that a real Langfuse 4.105.0 gave us."""

    def __init__(self, people, calls=()):
        self.people, self.calls, self.api = people, calls, Obj(metrics=Obj(metrics=self.metrics))

    def metrics(self, query):
        q = json.loads(query)
        dims = [d["field"] for d in q["dimensions"]]
        if dims == ["userId"]:
            return Obj(data=self.people[: q["config"]["row_limit"]])
        whole = sum(p["sum_totalCost"] for p in self.people)
        return Obj(data=[{"sum_totalCost": whole, "providedModelName": "demo-unknown", "sum_totalTokens": 5, "count_count": 1}] if dims else [{"sum_totalCost": whole}])

    def iter_observation_pages(self, **_):
        yield Obj(data=self.calls)
        yield Obj(data=[])


RANGE = datetime(2026, 11, 1, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC)


def test_calls_without_a_customer_are_kept_apart():
    got = read_costs(FakeLangfuse([{"userId": "cus_A", "sum_totalCost": 2.6}, {"userId": None, "sum_totalCost": 0.5}]), *RANGE)
    assert (got.by_customer, got.nobody, got.total, got.missing) == ({"cus_A": 2_600_000}, 500_000, 3_100_000, 0)


def test_more_customers_than_one_answer_holds():
    calls = [{"id": str(i), "userId": f"cus_{i % 3}", "totalCost": 0.1} for i in range(9)]
    got = read_costs(FakeLangfuse([{"userId": f"cus_{i}", "sum_totalCost": 0.3} for i in range(3)], calls + calls[:2]), *RANGE, most_rows=2)
    assert got.way == "single calls" and got.by_customer == {f"cus_{i}": 300_000 for i in range(3)} and got.missing == 0


def test_a_model_without_a_price_is_named():
    assert read_costs(FakeLangfuse([{"userId": "cus_B", "sum_totalCost": 0}]), *RANGE).no_price == {"demo-unknown": 1}


NOON = int(datetime(2026, 12, 1, 12, tzinfo=UTC).timestamp())


@pytest.fixture
def used(tmp_path):
    guard = Guard(tmp_path / "m.db")
    for customer, n in (("cus_a", 3), ("cus_b", 1)):
        for _ in range(n):
            guard.settle(guard.reserve(customer, ("m", 1), ("m", 1), now=NOON - 86400).call_id, 1)
    guard.failed(guard.reserve("cus_b", ("m", 1), ("m", 1), now=NOON - 86400).call_id)
    return guard


def test_the_meter_gets_each_day_once_even_two_weeks_later(used):
    stripe = FakeStripe()
    assert len(send_day(stripe, used, "2026-11-30", now=NOON)) == 2
    assert [e["payload"]["value"] for e in stripe.meter.values()] == ["3", "1"]
    stripe.meter.clear()  # Stripe has forgotten the identifiers
    assert send_day(stripe, used, "2026-11-30", now=NOON + 14 * 86400) == [] and stripe.meter == {}


def test_the_line_drops_while_sending(used):
    stripe = FakeStripe()
    stripe.fail_meter = 1
    with pytest.raises(ConnectionError):
        send_day(stripe, used, "2026-11-30", now=NOON)
    assert len(send_day(stripe, used, "2026-11-30", now=NOON + 600)) == 2


def test_an_unclear_send_older_than_a_day_goes_to_a_person(used):
    stripe = FakeStripe()
    stripe.fail_meter = 1
    with pytest.raises(ConnectionError):
        send_day(stripe, used, "2026-11-30", now=NOON)
    with pytest.raises(AskAPerson):
        send_day(stripe, used, "2026-11-30", now=NOON + 2 * 86400)
    assert stripe.meter == {}


@pytest.mark.parametrize("day", ["2026-12-01", "2026-12-02", "2026-10-20"])
def test_an_open_or_too_old_day_is_refused(used, day):
    with pytest.raises(ValueError):
        send_day(FakeStripe(), used, day, now=NOON)
