"""Needs no OpenSearch and no network."""
import json
import time

import pytest
import stripe

from declines import store
from declines.alerts import card_testing
from declines.receive import handle
from declines.rows import CODES, from_charge, group_of, to_charge
from declines.sample import EXPECTED_HASH, fingerprint, make_payments

ROWS = make_payments()
SECRET = "whsec_test_only_" + "x" * 16


def signed(event: dict, secret: str = SECRET) -> tuple[bytes, str]:
    body, now = json.dumps(event), int(time.time())
    return body.encode(), f"t={now},v1={stripe.WebhookSignature._compute_signature(f'{now}.{body}', secret)}"


def event(charge: dict, kind: str = "charge.failed", livemode: bool = False) -> dict:
    return {"id": "evt_1", "object": "event", "type": kind, "livemode": livemode, "data": {"object": charge}}


def test_the_sample_is_the_one_on_the_website():
    assert len(ROWS) == 5000
    assert fingerprint(ROWS) == EXPECTED_HASH


def test_a_record_holds_no_address_phone_or_long_number():
    record = json.dumps(from_charge(to_charge(ROWS[0])))
    for secret in ("Example Street", "555-0100", "line1", "phone"):
        assert secret not in record


def test_a_record_explains_the_refusal():
    row = next(r for r in ROWS if r["reason"] == "expired_card" and r["kind"] == "renewal")
    record = from_charge(to_charge(row))
    assert (record["status"], record["reason"], record["group"], record["kind"]) == ("failed", "expired_card", "ask", "renewal")
    blocked = to_charge(row) | {"outcome": {"type": "blocked", "reason": "highest_risk_level", "advice_code": "do_not_try_again"}}
    record = from_charge(blocked)
    assert record["blocked"] and record["group"] == "stop" and record["advice"] == "do_not_try_again"


def test_sparse_charges_do_not_break_it():
    charge = {"id": "ch_1", "created": 1, "status": "failed", "amount": 100, "currency": "usd", "outcome": None, "billing_details": None, "payment_method_details": None, "metadata": None}
    assert from_charge(charge)["reason"] == "no_reason_given"
    assert group_of("a_code_from_next_year") == "ask"
    assert from_charge(charge | {"description": "Subscription update"})["kind"] == "renewal"


def test_every_code_has_a_group():
    assert len(CODES) == 52
    assert {c["lane"] for c in CODES.values()} == {"later", "ask", "stop", "you"}


def test_only_signed_sandbox_messages_are_saved():
    saved, charge = [], to_charge(ROWS[1])
    body, signature = signed(event(charge))
    assert handle(body, signature, SECRET, saved.extend) == (200, "saved")
    assert saved[0]["id"] == charge["id"]
    assert handle(body, signature.replace("v1=", "v1=0"), SECRET, saved.extend)[0] == 400
    assert handle(body.replace(b"evt_1", b"evt_2"), signature, SECRET, saved.extend)[0] == 400
    assert handle(body, "", SECRET, saved.extend)[0] == 400
    assert handle(*signed(event(charge, livemode=True)), SECRET, saved.extend)[0] == 403
    assert handle(*signed(event(charge, "customer.updated")), SECRET, saved.extend) == (200, "not needed")
    assert len(saved) == 1


def test_if_it_cannot_save_stripe_is_asked_to_try_again():
    def broken(_):
        raise ConnectionError("down")

    body, signature = signed(event(to_charge(ROWS[1])))
    assert handle(body, signature, SECRET, broken)[0] == 503


def test_plain_http_only_on_this_computer(monkeypatch):
    for url in ("http://search.example.com:9200", "http://127.0.0.1.example.com:9200", "http://10.0.0.5:9200"):
        monkeypatch.setenv("OPENSEARCH_URL", url)
        with pytest.raises(SystemExit):
            store.connect()


def test_forget_needs_exactly_one_answer():
    with pytest.raises(ValueError):
        store.forget(None)
    with pytest.raises(ValueError):
        store.forget(None, email="a@b.c", older_than_days=3)


def test_the_alert_leaves_your_own_retries_out():
    assert card_testing()["inputs"][0]["search"]["query"]["query"]["bool"]["must_not"] == [{"term": {"kind": "renewal"}}]
