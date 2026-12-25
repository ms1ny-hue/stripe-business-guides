"""What each AI costs. EXAMPLE prices in dollars per million tokens: put in the ones from your AI company's price page.

Langfuse gets the same prices (see setup_langfuse.py). Without a price, Langfuse counts a call as $0 and says nothing.
"""
from decimal import Decimal

PRICES = {
    "demo-large": {"input": Decimal("3"), "output": Decimal("15"), "cache_read_input_tokens": Decimal("0.3")},
    "demo-small": {"input": Decimal("0.3"), "output": Decimal("1.5"), "cache_read_input_tokens": Decimal("0.03")},
}


class NoPrice(ValueError):
    pass


def cost_micros(model: str, usage: dict) -> int:
    """Dollars per million tokens times tokens is exactly millionths of a dollar."""
    if model not in PRICES:
        raise NoPrice(f"No price for {model!r}. Add it to PRICES and to Langfuse before you use it.")
    if unknown := set(usage) - set(PRICES[model]):
        raise NoPrice(f"No price for {sorted(unknown)} of {model!r}.")
    return round(sum(PRICES[model][kind] * count for kind, count in usage.items()))


# [guide:usage]
def split_usage(raw: dict) -> dict:
    """Puts the counts of an AI company into buckets that do not overlap, because Langfuse prices each bucket by itself.

    Some report the cached tokens INSIDE prompt_tokens. Then they must come off, or you count them twice.
    Others (input_tokens next to cache_read_input_tokens) already keep them apart.
    """
    if "prompt_tokens" in raw:
        cached = (raw.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        usage = {"input": raw["prompt_tokens"] - cached, "output": raw["completion_tokens"], "cache_read_input_tokens": cached}
    else:
        usage = {"input": raw["input_tokens"], "output": raw["output_tokens"], "cache_read_input_tokens": raw.get("cache_read_input_tokens") or 0}
        if raw.get("cache_creation_input_tokens"):  # storing text for later costs extra, so it needs its own price
            usage["cache_creation_input_tokens"] = raw["cache_creation_input_tokens"]
    if min(usage.values()) < 0:
        raise ValueError(f"These token counts cannot be right: {raw}")
    return {kind: count for kind, count in usage.items() if count}
# [/guide:usage]
