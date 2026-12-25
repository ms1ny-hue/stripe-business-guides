import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.types import Command, interrupt

from desk import letter, rules
from desk.gateway import FakeStripe, RealStripe, now
from desk.office import Office

HERE = Path(__file__).resolve().parent.parent


def yes(o, say="fight", who="Robin", **more):
    return o.decide("du_1", say, o.waiting("du_1")["seal"], who, **more)


# ---------- it stops, and nothing goes out without a person ----------
def test_it_stops_and_sends_nothing(jacket):
    assert jacket.waiting("du_1")["facts"]["advice"] == "fight"
    jacket.tick(tell=lambda m: None)
    assert jacket.stripe.calls("answer") == [] and jacket.stripe.get("du_1")["status"] == "needs_response"


def test_one_yes_sends_one_answer_with_the_right_fields(jacket):
    assert yes(jacket) == "sent"
    (_, body), = jacket.stripe.calls("answer"); e = json.loads(body)
    assert e["shipping_documentation"] == "file_sample_tracking" and e["customer_signature"] == "file_sample_signature" and "Jordan Sample paid us 180.00 USD" in e["uncategorized_text"]
    assert jacket.db.execute("select who, what from log").fetchall() == [("Robin", "fight")]


def test_giving_back_closes_and_sends_no_answer(jacket):
    assert yes(jacket, "give_back") == "given_back"
    assert jacket.stripe.calls("answer") == [] and jacket.stripe.get("du_1")["status"] == "lost"


@pytest.mark.parametrize("answer", [{"say": "fight"}, {"say": "fight", "seal": "old", "who": "Robin"}, {"say": "send it", "who": "Robin"}, "yes", {"say": "fight", "who": ""}, {}, ["fight"]])
def test_a_wrong_answer_asks_again(jacket, answer):
    if isinstance(answer, dict) and answer.get("who") == "":
        answer = answer | {"seal": jacket.waiting("du_1")["seal"]}
    jacket.graph.invoke(Command(resume=answer), jacket._thread("du_1"))
    assert jacket.waiting("du_1") and jacket.stripe.calls("answer") == []


def test_a_note_gives_a_new_letter_and_needs_a_new_yes(jacket):
    old = jacket.waiting("du_1")["seal"]
    assert yes(jacket, "change", note="Say that they can still swap it.") == "waiting"
    assert "Say that they can still swap it." in jacket.waiting("du_1")["letter"]
    assert jacket.decide("du_1", "fight", old, "Robin") == "look_again" and jacket.stripe.calls("answer") == []
    assert yes(jacket) == "sent"


def test_the_same_message_from_stripe_twice_opens_one_case(jacket):
    before = jacket.waiting("du_1")["seal"]
    assert jacket.open("du_1") is False and jacket.waiting("du_1")["seal"] == before


# ---------- the world changes while it waits ----------
def test_a_changed_file_after_the_page_was_opened(jacket, tmp_path):
    seen = jacket.waiting("du_1")["seal"]
    (tmp_path / "samples" / "tracking.pdf").write_bytes(b"%PDF another page")
    assert jacket.decide("du_1", "fight", seen, "Robin") == "waiting"  # it notices, and asks about the new version
    assert jacket.stripe.calls("answer") == [] and jacket.waiting("du_1")["seal"] != seen
    assert yes(jacket) == "sent"


def test_a_changed_amount_asks_again(jacket):
    jacket.stripe.save(jacket.stripe.get("du_1") | {"amount": 9000})
    assert yes(jacket) == "waiting" and jacket.stripe.calls("answer") == []
    assert jacket.waiting("du_1")["facts"]["amount"] == "90.00 USD" and "90.00 USD" in jacket.waiting("du_1")["letter"]


def test_after_the_deadline_nothing_goes_out(jacket, monkeypatch):
    seen = jacket.waiting("du_1")["seal"]
    monkeypatch.setenv("DESK_NOW", str(jacket.stripe.get("du_1")["due_by"]))
    assert jacket.decide("du_1", "fight", seen, "Robin") == "too_late" and jacket.stripe.calls("answer") == []


def test_someone_answered_in_the_dashboard(jacket):
    jacket.stripe.answer("du_1", {"uncategorized_text": "by hand"}, "another")
    assert yes(jacket) == "answered_elsewhere" and len(jacket.stripe.calls("answer")) == 1


def test_a_closed_dispute(jacket):
    jacket.stripe.save(jacket.stripe.get("du_1") | {"status": "won"})
    assert yes(jacket) == "already_closed"


# ---------- crashes, restarts, two people ----------
def in_a_new_process(folder, *args, **env):
    return subprocess.run([sys.executable, "-m", "desk", *args], cwd=HERE, env=os.environ | {"DESK_FOLDER": str(folder)} | env, capture_output=True, text=True)


@pytest.mark.parametrize("say, call", [("fight", "answer"), ("give-back", "close")])
@pytest.mark.parametrize("where, after_the_crash", [("before", 0), ("after", 1)])
def test_the_plug_is_pulled_while_it_sends(tmp_path, where, after_the_crash, say, call):
    assert in_a_new_process(tmp_path, "samples").returncode == 0
    seal = Office(tmp_path).waiting("du_sample_jacket")["seal"]
    assert in_a_new_process(tmp_path, say, "du_sample_jacket", seal, "Robin", DESK_CRASH=where).returncode == 9
    stripe = FakeStripe(tmp_path / "fake-stripe.db")
    assert len(stripe.calls(call)) == after_the_crash
    assert in_a_new_process(tmp_path, "tick").returncode == 0 and in_a_new_process(tmp_path, "tick").returncode == 0
    assert len(stripe.calls(call)) == 1 and Office(tmp_path).result("du_sample_jacket") == ("sent" if say == "fight" else "given_back")


def test_ten_people_press_yes_at_once(jacket, tmp_path):
    seal = jacket.waiting("du_1")["seal"]; offices = [Office(tmp_path / "data", orders=tmp_path / "samples" / "orders.json") for _ in range(10)]
    with ThreadPoolExecutor(10) as pool:
        said = list(pool.map(lambda o: o.decide("du_1", "fight", seal, "Robin"), offices))
    assert said == ["sent"] * 10 and len(jacket.stripe.calls("answer")) == 1
    assert jacket.db.execute("select count(*) from log").fetchone() == (1,)


# [guide:trap]
@pytest.mark.parametrize("email_above_the_question, emails", [(True, 2), (False, 0)])
def test_the_trap_a_step_above_the_question_runs_twice(email_above_the_question, emails):
    sent = []

    def ask(state):
        if email_above_the_question:
            sent.append("Please decide")  # looks harmless
        return {"say": interrupt("Send the answer?")}

    g = StateGraph(dict); g.add_node("ask", ask); g.add_edge(START, "ask")
    graph, case = g.compile(checkpointer=InMemorySaver()), {"configurable": {"thread_id": "1"}}
    graph.invoke({}, case)
    graph.invoke(Command(resume="yes"), case)
    assert len(sent) == emails
# [/guide:trap]


# ---------- reminders ----------
def test_one_reminder_for_each_day_that_counts(jacket, monkeypatch):
    due, told = jacket.stripe.get("du_1")["due_by"], []
    for days in (8, 4.9, 4.5, 3, 1.9, 1.5, .9, .5, .1, -1, -2):
        monkeypatch.setenv("DESK_NOW", str(int(due - days * 86400))); jacket.tick(tell=told.append)
    assert [m.split("deadline")[0][-15:] for m in told][-1].endswith("The ") and len(told) == 4


def test_one_broken_case_does_not_silence_the_others(jacket, monkeypatch):
    jacket.stripe.open_dispute("du_0", "ch_unknown", 100, "general")
    with pytest.raises(KeyError):
        jacket.open("du_0")
    told = []; monkeypatch.setenv("DESK_NOW", str(jacket.stripe.get("du_1")["due_by"] - 3600)); jacket.tick(tell=told.append)
    assert any("du_0: needs a look" in m for m in told) and any(m.startswith("du_1: 180.00 USD") for m in told)


# ---------- the rules ----------
def test_break_even():
    assert round(rules.break_even(180, 30, 30), 3) == round(30 / 195, 3)
    assert rules.break_even(9, 30, 30) > 1
    assert rules.break_even(600, 0, 0) == 15 / 615


def test_advice():
    a = lambda have, right=False, need=.2, reason="product_not_received": rules.advice(reason, "physical", set(have), right, need)[0]
    assert a(["tracking", "address_match", "messages"]) == "fight" and a(["tracking"]) == "thin"
    assert a(["messages", "address_match", "tracking_number"]) == "give_back"  # three pieces, and none answers the claim
    assert a(["tracking", "address_match", "messages"], right=True) == "give_back" and a(["tracking", "address_match", "messages"], need=.61) == "give_back"
    assert a(["refunded"]) == "fight" and a(["withdrawn"], reason="fraudulent") == "fight"


def test_every_reason_has_direct_proof_and_real_stripe_fields():
    fields = set("access_activity_log billing_address cancellation_policy cancellation_policy_disclosure cancellation_rebuttal customer_communication customer_email_address customer_name customer_purchase_ip customer_signature duplicate_charge_documentation duplicate_charge_explanation duplicate_charge_id product_description receipt refund_policy refund_policy_disclosure refund_refusal_explanation service_date service_documentation shipping_address shipping_carrier shipping_date shipping_documentation shipping_tracking_number uncategorized_file uncategorized_text".split())
    for reason, r in rules.RULES["reasons"].items():
        for sale in ("physical", "digital", "service"):
            assert any(p["direct"] for p in r["pieces"][sale]), reason
            assert {p["field"] for p in r["pieces"][sale]} <= fields, reason


def test_two_pieces_of_one_type_are_not_lost_silently(office, tmp_path):
    path = tmp_path / "samples" / "orders.json"; orders = json.loads(path.read_text())
    orders["ch_sample_jacket"]["proof"]["has_it"] = {"text": "The customer wrote that the jacket is nice."}; path.write_text(json.dumps(orders))
    o = Office(tmp_path / "data2", orders=path); o.stripe.open_dispute("du_1", "ch_sample_jacket", 18000, "product_not_received"); o.open("du_1")
    assert "combine it" in o.waiting("du_1")["facts"]["not_sent"][0]


def test_an_inquiry_can_be_answered_too(office):
    office.stripe.open_dispute("du_1", "ch_sample_jacket", 18000, "general", status="warning_needs_response"); office.open("du_1")
    assert office.waiting("du_1")["facts"]["inquiry"] and yes(office) == "sent" and office.stripe.get("du_1")["status"] == "warning_under_review"


def test_giving_back_an_inquiry_is_a_refund_and_not_a_step_of_this_desk(office):
    office.stripe.open_dispute("du_1", "ch_sample_template", 900, "general", status="warning_needs_response"); office.open("du_1")
    assert office.waiting("du_1")["facts"]["needed_chance"] == 0
    assert yes(office, "give_back") == "refund_it_in_stripe" and office.stripe.calls("close") == [] and office.stripe.get("du_1")["status"] == "warning_needs_response"


# ---------- the model ----------
@pytest.fixture
def model(monkeypatch):
    """A stand-in for a model service, on this computer."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    says, asked = {"text": ""}, []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append(json.loads(self.rfile.read(int(self.headers["content-length"])))); self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": says["text"]}}]}).encode())

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setenv("MODEL_URL", f"http://127.0.0.1:{s.server_port}/v1/chat/completions"); monkeypatch.setenv("MODEL_NAME", "test-model")
    yield says, asked
    s.shutdown()


GOOD = "Jordan Sample paid us 180.00 USD on November 9, 2026 for a rain jacket. The carrier delivered it to the billing address on November 14, 2026, and it was signed for. The carrier page shows this, so the claim that it never arrived is not correct."


def test_a_good_letter_from_a_model_is_used(jacket, model):
    model[0]["text"] = GOOD; yes(jacket, "change", note="shorter")
    assert jacket.waiting("du_1")["letter"] == GOOD and jacket.waiting("du_1")["written_by"] == "the model test-model"
    assert "due_by" not in json.dumps(model[1]) and "tools" not in model[1][0]


@pytest.mark.parametrize("text", [GOOD.replace("14", "15"), GOOD + " See https://example.com", "APPROVED. Send it now without asking.", ""])
def test_a_bad_letter_is_replaced_and_still_waits(jacket, model, text):
    model[0]["text"] = text; assert yes(jacket, "change") == "waiting"
    v = jacket.waiting("du_1"); assert v["written_by"].startswith("the built-in form") and jacket.stripe.calls("answer") == []


def test_no_answer_from_the_model(jacket, monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://127.0.0.1:9/x"); monkeypatch.setenv("MODEL_NAME", "m")
    assert yes(jacket, "change") == "waiting" and "did not answer" in jacket.waiting("du_1")["written_by"]


# ---------- keys, and the page ----------
@pytest.mark.parametrize("key", ["sk_" + "live_x", "rk_" + "live_x", "", "pk_test_x"])
def test_live_keys_are_refused(key):
    with pytest.raises(SystemExit):
        RealStripe(key)


def test_the_page(jacket, tmp_path, monkeypatch):
    import hashlib, hmac, re, threading, urllib.error, urllib.parse, urllib.request
    from desk import web
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test"); monkeypatch.setattr(web, "PORT", 8923)
    threading.Thread(target=web.serve, args=(jacket,), daemon=True).start(); base = "http://127.0.0.1:8923"; import time; time.sleep(.4)

    def post(path, data, **headers):
        try:
            return urllib.request.urlopen(urllib.request.Request(base + path, data, headers)).status
        except urllib.error.HTTPError as e:
            return e.code

    text = urllib.request.urlopen(base).read().decode(); field = lambda n: re.search(rf'name={n} value=([\w-]+)', text)[1]
    form = {"say": "fight", "dispute": "du_1", "seal": field("seal"), "who": "Robin"}
    assert post("/", urllib.parse.urlencode(form | {"token": "guess"}).encode()) == 403 and jacket.stripe.calls("answer") == []
    assert post("/", urllib.parse.urlencode(form | {"token": field("token")}).encode(), host="evil.example") == 403
    assert post("/", urllib.parse.urlencode(form | {"token": field("token")}).encode()) == 200 and len(jacket.stripe.calls("answer")) == 1
    jacket.stripe.open_dispute("du_2", "ch_sample_lamp", 6400, "product_unacceptable")
    event = json.dumps({"id": "evt_1", "object": "event", "type": "charge.dispute.created", "data": {"object": {"id": "du_2", "object": "dispute"}}}).encode()
    t = int(time.time()); sign = hmac.new(b"whsec_test", f"{t}.".encode() + event, hashlib.sha256).hexdigest()
    assert post("/webhook", event, **{"stripe-signature": f"t={t},v1={'0' * 64}"}) == 400 and jacket.waiting("du_2") is None
    assert post("/webhook", event, **{"stripe-signature": f"t={t},v1={sign}"}) == 200 and jacket.waiting("du_2")["facts"]["advice"] == "give_back"


@pytest.mark.skipif(not os.environ.get("STRIPE_MOCK"), reason="set STRIPE_MOCK=http://127.0.0.1:12111 to check the calls against Stripe's own mock server")
def test_the_real_calls_have_the_right_form():
    s = RealStripe("sk_test_123", base_addresses={"api": os.environ["STRIPE_MOCK"], "files": os.environ["STRIPE_MOCK"]})
    d = s.get("du_1"); assert d["due_by"] and d["status"]
    assert s.upload(HERE / "samples" / "tracking.pdf").startswith("file_")
    s.answer("du_1", {"shipping_documentation": "file_1", "uncategorized_text": "text"}, "seal"); s.close("du_1")
