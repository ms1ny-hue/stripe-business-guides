"""Fixed rules. No model is asked here. The same rules.json drives the page at agenticfinancehq.com."""
import json
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "rules.json").read_text(encoding="utf-8"))
FEES, TOP_CHANCE = RULES["fees"], RULES["top_chance"]


def pieces_for(reason: str, sale: str) -> list[dict]:
    return RULES["reasons"].get(reason, RULES["reasons"]["general"])["pieces"][sale]


# [guide:rules]
def break_even(amount: float, minutes: float, hourly: float) -> float:
    """The chance to win that you need, so that answering by hand is worth it. 1.0 or more: never."""
    fee = FEES["countered"]  # you pay it to answer, and get it back only if you win
    return (fee + minutes / 60 * hourly) / (amount + fee)


def advice(reason: str, sale: str, have: set[str], customer_is_right: bool, needed: float) -> tuple[str, str]:
    if customer_is_right:
        return "give_back", "Your own records say that the customer is right."
    if needed > TOP_CHANCE:
        return "give_back", f"You would need to win {needed:.0%} of cases like this. That is too much for this amount."
    known = [p for p in pieces_for(reason, sale) if p["id"] in have]
    if not any(p["direct"] for p in known):
        return "give_back", "Nothing in the file answers what the customer says."
    if have & {"refunded", "withdrawn"} or len(known) >= 3:
        return "fight", "The file answers the claim directly."
    return "thin", "There is direct proof, but little around it. Look for one or two more pieces."
# [/guide:rules]
