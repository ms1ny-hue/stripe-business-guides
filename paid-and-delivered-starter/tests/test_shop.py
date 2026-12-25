"""The parts of the good shop, one rule at a time. The stand-ins run as real programs."""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest

from shop import book, nightly, worker
from standins_sign import sign

HERE = Path(__file__).parent.parent


def message(sid="cs_test_x", kind="checkout.session.completed"):
    return json.dumps({"id": "evt_1", "object": "event", "type": kind, "data": {"object": {"id": sid, "object": "checkout.session"}}}).encode()


def knock(town, body, header):
    return town.t.http.post(town.t.url["shop"] + "/webhook", content=body, headers={"stripe-signature": header}).status_code


def test_a_signed_message_is_written_down(town):
    assert knock(town, message(), sign(message())) == 200
    assert town.state("cs_test_x") == "to_do"


@pytest.mark.parametrize("header", ["", "t=1,v1=abc", sign(message(), secret="whsec_other"), sign(message(), at=int(time.time()) - 600), sign(message("cs_test_y"))])
def test_a_message_that_is_not_from_stripe_is_refused(town, header):
    assert knock(town, message(), header) == 400
    assert town.state("cs_test_x") is None


def test_other_messages_are_ignored(town):
    body = message(kind="customer.created")
    assert knock(town, body, sign(body)) == 200
    assert town.state("cs_test_x") is None


def test_two_hundred_messages_about_ten_orders_make_ten_orders(town):
    """Twenty at a time. An early version shared one database connection between threads and failed here now and then."""
    def ring(i):
        body = message(f"cs_test_{i % 10}")
        return httpx.post(town.t.url["shop"] + "/webhook", content=body, headers={"stripe-signature": sign(body)}, trust_env=False).status_code
    with ThreadPoolExecutor(20) as pool:
        assert set(pool.map(ring, range(200))) == {200}
    assert town.db.execute("select count(*) from orders").fetchone()[0] == 10


def test_four_workers_share_thirty_orders_and_deliver_each_once(town):
    for _ in range(30):
        book.note(town.db, town.t.pay(), "message")

    def worker_loop(_):
        db, done = book.open_book(town.config.db), 0
        with httpx.Client(timeout=20, trust_env=False) as http:
            while worker.work_once(db, town.client, http, town.config):
                done += 1
        return done
    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(worker_loop, range(4))) == 30
    assert town.new_places() == 30


def test_an_order_taken_by_a_worker_that_died_comes_back(town):
    book.note(town.db, town.t.pay(), "message")
    assert book.claim(town.db, 0.2) is not None
    assert town.work() is None
    time.sleep(0.25)
    assert town.work() == "delivered"


def test_paid_only_when_stripe_says_so(town):
    sid = town.t.pay(how="bank")
    book.note(town.db, sid, "message")
    assert town.work() == "waiting"
    assert town.work() is None and town.new_places() == 0
    town.t.post("stripe", "/_bank", id=sid, ok=True)
    town.t.stripe_sends()  # the second message wakes the waiting order
    assert town.work() == "delivered" and town.new_places() == 1


def test_a_bank_payment_that_fails_delivers_nothing(town):
    sid = town.t.pay(how="bank")
    town.t.post("stripe", "/_bank", id=sid, ok=False)
    book.note(town.db, sid, "message")
    assert town.work() == "not_paid" and town.new_places() == 0


def test_opening_the_thank_you_page_too_early_does_not_spoil_the_order(town):
    sid = town.t.pay(how="open")
    assert town.t.customer_sees_thanks(sid) == 200
    assert town.work() == "waiting" and town.new_places() == 0
    town.t.pay(id=sid)
    town.t.stripe_sends()
    assert town.work() == "delivered" and town.new_places() == 1


def test_a_made_up_order_number_gets_nothing(town):
    for sid in ("cs_test_made_up", "cs_live_1", "<script>", "cs_test_" + "x" * 300):
        assert town.t.customer_sees_thanks(sid) == 404
    assert town.work() is None


def test_refunded_before_delivery_is_not_delivered(town):
    sid = town.t.pay()
    town.t.post("stripe", "/_refund", id=sid)
    book.note(town.db, sid, "nightly_check")
    assert town.work() == "refunded" and town.new_places() == 0


def test_a_delivery_side_that_stays_down_ends_with_a_person(town):
    sid = town.t.pay()
    book.note(town.db, sid, "message")
    town.t.post("goods", "/_mood", fail=9)
    assert [town.work() for _ in range(3)] == ["try_later", "try_later", "needs_a_person"]
    assert town.t.http.get(town.t.url["shop"] + "/health").json() == {"ok": False, "late_orders": 1}


def test_one_strange_order_does_not_stop_the_others(town):
    book.note(town.db, "cs_test_unknown_to_stripe", "message")
    good = town.t.pay()
    book.note(town.db, good, "message")
    assert {town.work() for _ in range(2)} == {"try_later", "delivered"}
    assert town.state(good) == "delivered"


def test_the_nightly_check_reads_every_page_and_finds_the_missing(town):
    known = {town.t.pay() for _ in range(4)}
    for sid in known:
        book.note(town.db, sid, "message")
    missing = {town.t.pay() for _ in range(7)}  # the stand-in shows 3 to a page
    old = town.t.pay(days_ago=30)
    found = set(nightly.check(town.db, town.client, days=7))
    assert missing <= found and not known & found and old not in found
    assert nightly.check(town.db, town.client, days=7) == []


def test_an_answer_that_got_lost_does_not_deliver_twice(town):
    sid = town.t.pay()
    book.note(town.db, sid, "message")
    session = town.client.v1.checkout.sessions.retrieve(sid)
    worker.deliver(town.http, town.config, session)  # delivered, but never written down
    assert town.work() == "delivered" and town.new_places() == 1


@pytest.mark.parametrize("change", [{"STRIPE_KEY": "sk_live_x"}, {"STRIPE_KEY": "rk_live_x"}, {"STRIPE_KEY": ""}, {"STRIPE_WEBHOOK_SECRET": ""}])
def test_the_shop_does_not_start_with_a_live_or_missing_key(change):
    env = {**os.environ, "STRIPE_KEY": "sk_test_x", "STRIPE_WEBHOOK_SECRET": "whsec_x", **change}
    assert subprocess.run([sys.executable, "-c", "from shop.config import load; load()"], cwd=HERE, env=env, capture_output=True).returncode != 0


@pytest.mark.skipif("STRIPE_MOCK" not in os.environ, reason="set STRIPE_MOCK=http://127.0.0.1:12111 to run it")
def test_our_two_questions_have_the_form_that_stripe_expects():
    from shop.config import Config, stripe_client
    client = stripe_client(Config("sk_test_x", "whsec_x", os.environ["STRIPE_MOCK"], "", "", 1, 1, 1))
    assert client.v1.checkout.sessions.retrieve("cs_test_1", {"expand": ["payment_intent.latest_charge"]}).object == "checkout.session"
    assert client.v1.checkout.sessions.list({"status": "complete", "created": {"gte": 1}, "limit": 100}).object == "list"
