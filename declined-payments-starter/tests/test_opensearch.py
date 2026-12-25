"""Runs against a real OpenSearch:   docker compose up -d --wait"""
import hashlib
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from opensearchpy import RequestError

import demo
from declines import alerts
from declines import questions as q
from declines.rows import from_charge, to_charge
from declines.sample import DAY, NEW_FORM, TESTER, make_payments
from declines.store import connect, create, forget, save

CASES = json.loads((Path(__file__).parent / "cases.json").read_text())
ROWS = make_payments()
INDEX = "payments-test"


@pytest.fixture(scope="session")
def client():
    c = connect()
    if not c.ping():
        pytest.skip("OpenSearch is not running. Start it with: docker compose up -d --wait")
    yield c
    c.indices.delete(index="payments-test*", ignore_unavailable=True)


def fresh(client, name: str) -> str:
    client.indices.delete(index=name, ignore_unavailable=True)
    create(client, name, alias=None)
    return name


@pytest.fixture(scope="session")
def shop(client):
    fresh(client, INDEX)
    save(client, [from_charge(to_charge(r)) for r in ROWS], INDEX)
    client.indices.refresh(index=INDEX)
    return INDEX


@pytest.mark.parametrize("case", CASES, ids=lambda c: json.dumps(c["ask"]))
def test_the_searches_of_the_game_give_the_same_payments(client, shop, case):
    hits = client.search(index=shop, body={"query": case["query"], "size": 10000, "sort": [{"id": "asc"}], "_source": False})["hits"]["hits"]
    ids = [h["_id"].removeprefix("ch_") for h in hits]
    assert len(ids) == case["count"]
    assert hashlib.sha256(",".join(ids).encode()).hexdigest() == case["ids"]


def test_the_three_problems_with_the_numbers_of_the_page(client, shop):
    r = demo.report(client, shop)
    assert (r["tries"], r["failed"]) == (5000, 1126)
    [night], [uk], dead = r["nights"], r["turns"], r["dead"]
    assert (night["tries"], night["cents"], night["went_through"]) == (412, 100, 11)
    assert (uk["country"], uk["reason"], uk["tries"], uk["people"], uk["unpaid"]) == ("GB", "authentication_required", 288, 202, 178)
    assert NEW_FORM <= uk["first"] < NEW_FORM + DAY
    assert (len(dead), sum(d["tries"] for d in dead)) == (41, 164)
    assert (r["rest_tries"], r["rest_failed"]) == (4136, 273)


def test_repeated_and_late_messages_change_nothing(client):
    index = fresh(client, "payments-test-order")
    done = from_charge(to_charge(ROWS[5]))
    pending = done | {"status": "pending", "reason": "", "group": ""}
    assert save(client, [done], index)["new"] == 1
    assert save(client, [pending, done, pending], index) == {"new": 0, "already_known": 3}
    assert client.get(index=index, id=done["id"])["_source"]["status"] == done["status"]
    assert save(client, [pending | {"id": "ch_x"}, done | {"id": "ch_x"}], index)["new"] == 2


def test_four_senders_in_any_order(client):
    index = fresh(client, "payments-test-race")
    final = [from_charge(to_charge(r)) for r in ROWS[:150]]
    messages = (final + [f | {"status": "pending", "reason": "", "group": ""} for f in final]) * 3
    random.Random(7).shuffle(messages)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda i: save(client, messages[i::4], index), range(4)))
    client.indices.refresh(index=index)
    hits = client.search(index=index, body={"size": 1000})["hits"]["hits"]
    assert {h["_id"]: h["_source"]["status"] for h in hits} == {f["id"]: f["status"] for f in final}


def test_an_unknown_field_is_refused(client):
    index = fresh(client, "payments-test-strict")
    with pytest.raises(RequestError):
        client.index(index=index, body={"home_address": "1 Example Street"})


def shifted(client, name: str, moment: int) -> str:
    """The shop as it looked at one moment, moved to now."""
    index, move = fresh(client, name), int(time.time()) - moment
    save(client, [from_charge(to_charge(r)) | {"at": r["at"] + move} for r in ROWS if moment - 3 * DAY < r["at"] <= moment], index)
    client.indices.refresh(index=index)
    return index


@pytest.mark.parametrize("name, moment, rings", [
    ("twelve minutes into the attack", TESTER + 720, True),
    ("the evening before", TESTER - 6 * 3600, False),
    ("the hour in which 23 dead cards are tried", ROWS[0]["at"] // DAY * DAY + 61 * DAY + 7 * 3600, False),
])
def test_the_card_testing_alert(client, name, moment, rings):
    index = shifted(client, "payments-test-alert", moment)
    monitor = alerts.create(client, alerts.card_testing(index))
    try:
        [result] = alerts.try_now(client, monitor)["trigger_results"].values()
        assert result["error"] is None
        assert result["triggered"] is rings, name
    finally:
        alerts.delete(client, monitor)


@pytest.mark.parametrize("moment, countries", [(NEW_FORM - 60, set()), (NEW_FORM + 5 * DAY + 14 * 3600, {"GB"})])
def test_the_country_alert(client, moment, countries):
    index = shifted(client, "payments-test-country", moment)
    monitor = alerts.create(client, alerts.country_fails(index, tries=5))
    try:
        [result] = alerts.try_now(client, monitor)["trigger_results"].values()
        assert result["error"] is None
        assert {b.split("#")[0] for b in result["agg_result_buckets"]} == countries
    finally:
        alerts.delete(client, monitor)


def test_forget_one_customer_and_old_records(client):
    index = fresh(client, "payments-test-forget")
    save(client, [from_charge(to_charge(r)) for r in ROWS if "okafor" in r["email"]], index)
    client.indices.refresh(index=index)
    assert forget(client, email="Grace.Okafor0001@example.com", index=index) == 2
    assert forget(client, older_than_days=36500, index=index) == 0
    client.index(index=index, id="old", body={"at": 1_000_000_000}, refresh=True)
    assert forget(client, older_than_days=3650, index=index) == 1
    assert client.count(index=index)["count"] == 2
