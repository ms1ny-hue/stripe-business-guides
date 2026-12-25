"""A small AI feature. The AI is a stand-in that counts words, so everything runs offline."""
import re
from collections.abc import Callable
from dataclasses import dataclass

from langfuse import propagate_attributes

from .guard import Guard
from .prices import cost_micros, split_usage

LARGE, SMALL, MOST_WORDS_OUT = "demo-large", "demo-small", 300
CUSTOMER = re.compile(r"cus_[A-Za-z0-9]{1,200}")
STOPPED = "You have used all the AI help in your plan this month. It starts again on the 1st. Need more now? Write to us and we will sort it out."


@dataclass(frozen=True)
class Answer:
    text: str
    kind: str
    cost: int  # micros


def stand_in(model: str, messages: list[str]) -> tuple[str, dict]:
    """Plays an AI company: an answer, and how many tokens it counted. Swap in your own call here."""
    count = sum(tokens(m) for m in messages)
    return f"({model}) Here is a made-up answer to: {messages[-1][:60]}", {"input_tokens": count, "output_tokens": 40}


def tokens(text: str) -> int:
    """A rough count: about three English words for four tokens. Good enough to reserve money, never to bill."""
    return max(1, -(-len(text.split()) * 4 // 3))


# [guide:answer]
def answer(
    customer: str, messages: list[str], *, guard: Guard, langfuse, call: Callable = stand_in, keep: int = 10
) -> Answer:
    if not CUSTOMER.fullmatch(customer or ""):
        raise ValueError("Every AI call needs a Stripe customer ID. Whose cost is it?")
    messages = messages[-(2 * keep + 1):]  # the last questions and answers, not the whole chat
    asked = sum(tokens(m) for m in messages) * 2 + 200  # our count is rough, so reserve twice as much
    most = {m: cost_micros(m, {"input": asked, "output": MOST_WORDS_OUT * 2}) for m in (LARGE, SMALL)}
    decision = guard.reserve(customer, (LARGE, most[LARGE]), (SMALL, most[SMALL]))
    if decision.kind == "stop":
        return Answer(STOPPED, "stop", 0)
    model = SMALL if decision.kind == "small" else LARGE

    # The customer ID, the model and the counts go to Langfuse. The words of the customer do not.
    record = langfuse.start_as_current_observation(name="answer", as_type="generation", model=model)
    with propagate_attributes(user_id=customer), record as seen:
        try:
            text, raw = call(model, messages)
        except Exception:
            guard.failed(decision.call_id)
            raise
        usage = split_usage(raw)
        cost = cost_micros(model, usage)
        guard.settle(decision.call_id, cost)
        seen.update(usage_details=usage)
    return Answer(text, decision.kind, cost)
# [/guide:answer]
