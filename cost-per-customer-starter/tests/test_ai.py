import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from langfuse import Langfuse

from margin import ai
from margin.guard import Guard
from margin.prices import NoPrice, cost_micros, split_usage


def test_answer_costs_money_and_is_written_down(guard, quiet):
    got = ai.answer("cus_a", ["Where is my order?"], guard=guard, langfuse=quiet)
    assert got.kind == "ok" and got.cost > 0
    assert sum(guard.by_customer(time.strftime("%Y-%m", time.gmtime())).values()) == got.cost


@pytest.mark.parametrize("who", ["", None, "dana@example.com", "Dana", "cus_"])
def test_no_call_without_a_stripe_customer_id(guard, quiet, who):
    with pytest.raises(ValueError):
        ai.answer(who, ["Hi"], guard=guard, langfuse=quiet, call=lambda *a: pytest.fail("called the AI"))


def test_the_words_never_go_to_langfuse(guard):
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    seen = InMemorySpanExporter()
    lf = Langfuse(public_key="pk-lf-memory", secret_key="sk-lf-memory", base_url="http://127.0.0.1:9", span_exporter=seen)
    ai.answer("cus_a", ["My private question about Dana"], guard=guard, langfuse=lf)
    lf.flush()
    spans = seen.get_finished_spans()
    everything = str([dict(s.attributes) for s in spans])
    assert len(spans) == 1 and "cus_a" in everything and "demo-large" in everything and "Dana" not in everything and "made-up answer" not in everything


def test_langfuse_down_changes_nothing_for_the_customer(guard, caplog):
    lf = Langfuse(public_key="pk-lf-down", secret_key="sk-lf-down", base_url="http://127.0.0.1:9", timeout=1)
    start = time.monotonic()
    got = ai.answer("cus_a", ["Hello?"], guard=guard, langfuse=lf)
    assert got.kind == "ok" and time.monotonic() - start < 1


def test_a_failed_call_gives_the_money_back(guard, quiet):
    def broken(*_):
        raise TimeoutError

    with pytest.raises(TimeoutError):
        ai.answer("cus_a", ["Hi"], guard=guard, langfuse=quiet, call=broken)
    month, day = time.strftime("%Y-%m", time.gmtime()), time.strftime("%Y-%m-%d", time.gmtime())
    assert guard.by_customer(month) == {"cus_a": 0} and guard.answers_on(day) == {}


def test_first_large_then_small_then_stop(tmp_path, quiet):
    guard = Guard(tmp_path / "g.db", limit=60_000)
    kinds = [ai.answer("cus_a", ["word " * 600], guard=guard, langfuse=quiet).kind for _ in range(200)]
    assert kinds[0] == "ok" and "small" in kinds and kinds[-1] == "stop" and kinds == sorted(kinds, key=["ok", "small", "stop"].index)
    assert guard.by_customer(time.strftime("%Y-%m", time.gmtime()))["cus_a"] <= 60_000
    assert ai.answer("cus_b", ["Hi"], guard=guard, langfuse=quiet).kind == "ok"


def test_fifty_calls_at_once_do_not_break_the_limit(tmp_path):
    guard = Guard(tmp_path / "g.db", limit=100_000)
    with ThreadPoolExecutor(25) as pool:
        got = list(pool.map(lambda _: guard.reserve("cus_a", ("demo-large", 9_000), ("demo-small", 9_000)), range(50)))
    assert sum(d.kind != "stop" for d in got) == 11 and guard.by_customer(time.strftime("%Y-%m", time.gmtime())) == {"cus_a": 99_000}


def test_a_new_month_starts_at_zero(guard):
    nov = 1_795_996_799  # 2026-11-29T23:59:59Z
    assert guard.reserve("cus_a", ("m", 1_000_000), ("m", 1_000_000), now=nov).kind == "ok"
    assert guard.reserve("cus_a", ("m", 1), ("m", 1), now=nov).kind == "stop"
    assert guard.reserve("cus_a", ("m", 1), ("m", 1), now=nov + 2 * 86400).kind == "ok"


def test_only_the_last_messages_are_sent(guard, quiet):
    got = []
    ai.answer("cus_a", [f"m{i}" for i in range(100)], guard=guard, langfuse=quiet, keep=5, call=lambda model, m: got.append(m) or ("x", {"input_tokens": 1, "output_tokens": 1}))
    assert got == [[f"m{i}" for i in range(89, 100)]]


def test_token_buckets_do_not_overlap():
    assert split_usage({"prompt_tokens": 17903, "completion_tokens": 5, "prompt_tokens_details": {"cached_tokens": 17817}}) == {"input": 86, "output": 5, "cache_read_input_tokens": 17817}
    assert split_usage({"input_tokens": 86, "output_tokens": 5, "cache_read_input_tokens": 17817}) == {"input": 86, "output": 5, "cache_read_input_tokens": 17817}
    with pytest.raises(ValueError):
        split_usage({"prompt_tokens": 1, "completion_tokens": 1, "prompt_tokens_details": {"cached_tokens": 2}})


def test_a_model_or_a_token_kind_without_a_price_is_an_error_and_not_zero():
    assert cost_micros("demo-large", {"input": 1_000_000, "output": 100_000, "cache_read_input_tokens": 1_000_000}) == 3_000_000 + 1_500_000 + 300_000
    with pytest.raises(NoPrice):
        cost_micros("brand-new-model", {"input": 5})
    with pytest.raises(NoPrice):
        cost_micros("demo-large", {"input": 5, "cache_creation_input_tokens": 100})
