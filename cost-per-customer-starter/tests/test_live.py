"""Runs against a real Langfuse. LANGFUSE_BASE_URL, LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY must point to a throwaway project."""
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from langfuse import Langfuse, propagate_attributes
from opentelemetry.sdk.trace import TracerProvider

import nightly
from load_demo import load
from margin import ai
from margin.customers import CUSTOMERS, FEE_CENTS, PLAN_CENTS, chat_tokens
from margin.guard import Guard
from margin.langfuse_costs import read_costs
from margin.prices import cost_micros
from margin.report import compare, problems
from margin.stand_ins import FakeStripe
from margin.stripe_money import Money
from setup_langfuse import set_prices

pytestmark = pytest.mark.live


@pytest.fixture
def place(request):
    """Its own environment name for each test, so that tests do not see each other's calls."""
    name = f"t-{uuid.uuid4().hex[:10]}"
    from langfuse._client.resource_manager import LangfuseResourceManager

    LangfuseResourceManager.reset()
    lf = Langfuse(environment=name, tracer_provider=TracerProvider())  # or each new client would send the calls of the others too
    set_prices(lf)
    return lf, name


def wait(place, enough, seconds=60, **more):
    lf, name = place
    lf.flush()
    now = datetime.now(UTC)
    until = time.monotonic() + seconds
    # Calls can arrive between two questions, so also wait until the customers add up to the whole.
    while True:
        got = read_costs(lf, now - timedelta(hours=1), now + timedelta(minutes=5), name, **more)
        if (enough(got) and abs(got.missing) < 100) or time.monotonic() > until:
            return got
        time.sleep(1)


def test_prices_are_set_once(place):
    assert set_prices(place[0]) == []


def test_the_small_ai_feature_and_langfuse_agree(place, tmp_path):
    guard = Guard(tmp_path / "live.db")
    for customer, n in (("cus_liveA", 3), ("cus_liveB", 1)):
        for i in range(n):
            ai.answer(customer, ["word " * (50 + i)], guard=guard, langfuse=place[0])
    own = guard.by_customer(f"{datetime.now(UTC):%Y-%m}")
    got = wait(place, lambda c: c.total >= sum(own.values()))
    assert got.by_customer == own and problems(got, Money({c: 4728 for c in own}), own) == []


def test_no_customer_no_price_and_cached_tokens(place):
    lf, _ = place
    def call(who, model, usage):
        def go():
            with lf.start_as_current_observation(name="x", as_type="generation", model=model) as seen:
                seen.update(usage_details=usage)
        if who:
            with propagate_attributes(user_id=who):
                go()
        else:
            go()
    call("cus_cache", "demo-large", {"input": 1000, "output": 100, "cache_read_input_tokens": 50_000})
    call(None, "demo-large", {"input": 1000, "output": 0})
    call("cus_new", "model-nobody-priced", {"input": 9000, "output": 9})
    got = wait(place, lambda c: c.no_price and c.nobody and "cus_cache" in c.by_customer)
    assert got.by_customer == {"cus_cache": 3000 + 1500 + 15_000, "cus_new": 0} and got.nobody == 3000 and got.no_price == {"model-nobody-priced": 1}


def test_the_forty_customers(place):
    sent = load(place[0])
    want = {c["id"]: c["chats"] * cost_micros("demo-large", chat_tokens(c)) for c in CUSTOMERS}
    got = wait(place, lambda c: c.total >= sum(want.values()) - 100)
    assert sent == sum(c["chats"] for c in CUSTOMERS)
    assert got.by_customer.keys() == want.keys() and max(abs(got.by_customer[k] - want[k]) for k in want) <= 1
    rows = compare(got, Money({c["id"]: PLAN_CENTS - FEE_CENTS for c in CUSTOMERS}))
    assert [r.customer for r in rows if r.flag == "loses"] == [f"cus_demo0{i}" for i in (1, 2, 3, 4, 5)]
    pages = wait(place, lambda c: c.missing < 100, most_rows=10)
    assert pages.way == "single calls" and max(abs(pages.by_customer[k] - want[k]) for k in want) <= 1


def test_the_last_moment_of_a_month_is_in_and_the_first_of_the_next_is_not(place):
    lf, name = place
    ai_time = datetime.now(UTC)
    with propagate_attributes(user_id="cus_edge"), lf.start_as_current_observation(name="x", as_type="generation", model="demo-large") as seen:
        seen.update(usage_details={"input": 1000, "output": 0})
    lf.flush()
    row = None
    for _ in range(60):
        row = next((r for p in lf.iter_observation_pages(environment=name, from_start_time=ai_time - timedelta(minutes=1)) for r in p.data), None)
        if row:
            break
        time.sleep(1)
    at = (row if isinstance(row, dict) else row.dict())["startTime"]
    assert read_costs(lf, at, at + timedelta(milliseconds=2), name).total == 3000
    assert read_costs(lf, at - timedelta(minutes=1), at, name).total == 0


@pytest.mark.parametrize("extra", [[], ["--exact"]])
def test_the_nightly_job_from_start_to_end(place, tmp_path, monkeypatch, capsys, extra):
    """Real Langfuse, stand-in for Stripe."""
    lf, name = place
    now, guard = datetime.now(UTC), Guard(tmp_path / "own.db")
    for _ in range(3):
        ai.answer("cus_job", ["word " * 90], guard=guard, langfuse=lf)
    own = guard.by_customer(f"{now:%Y-%m}")
    wait(place, lambda c: c.by_customer == own)
    shop = FakeStripe()
    shop.pay("cus_job", 4900, int(now.timestamp()) - 1)
    shop.pay("cus_silent", 4900, int(now.timestamp()) - 1)
    monkeypatch.setattr(nightly, "sandbox_client", lambda key: shop)
    monkeypatch.setattr(nightly, "Langfuse", lambda: lf)
    monkeypatch.setenv("STRIPE_API_KEY", "rk_test_x")
    code = nightly.main([f"{now:%Y-%m}", "--environment", name, "--csv", str(tmp_path / "o" / "x.csv"), "--records", str(tmp_path / "own.db"), *extra])
    said = capsys.readouterr().out
    assert code == 0, said
    assert "All 2 customers: $94.56 received" in said and (tmp_path / "o" / "x.csv").read_text().count("\n") == 3
