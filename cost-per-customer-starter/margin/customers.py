"""The 40 made-up customers of the guide, and what their chats use."""
import json
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
CUSTOMERS = json.loads((DATA / "customers.json").read_text(encoding="utf-8"))
PLAN_CENTS, FEE_CENTS = 4900, 172  # $49 a month. 2.9% + $0.30, the standard US online card fee on Stripe's price page.


def chat_tokens(c: dict, keep: int | None = None) -> dict:
    """Every message sends the fixed instructions, the remembered messages and the new question again."""
    turns, both = c["turns"], c["q"] + c["a"]
    m = turns - 1 if keep is None else min(keep, turns - 1)
    old = both * (m * (m + 1) // 2 + m * (turns - 1 - m))
    return {"input": turns * (c["sys"] + c["q"]) + old, "output": turns * c["a"]}
