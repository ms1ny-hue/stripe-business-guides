"""The model drafts one letter from the facts. It gets no tools, no keys and no say in the decision."""
import json
import os
import re
import urllib.request

STYLE = ("Write a short, neutral letter from a shop to a card issuer about one disputed payment. Use only the facts given. At most 150 words. "
         "Tell what happened in the order of the dates, say which attached page shows it, and answer the claim in the last sentence. No insults, no threats, no guesses, no links.")


def plain(facts: dict, note: str = "") -> str:
    """The stand-in. It fills a form, so that the demo and the tests need no model."""
    story = " ".join(f"On {day}, {what[0].lower() + what[1:]}." for day, what in facts["events"])
    pages = ", ".join(p["short"] for p in facts["pieces"])
    return f"{facts['customer']} paid us {facts['amount']} on {facts['paid_on']} for this: {facts['what']}. {story} We attach: {pages}. The claim is {facts['claim']}. The attached pages answer it.{' ' + note if note else ''}"


def ask_model(facts: dict, note: str) -> str:
    """Any service with an OpenAI-style chat address, for example one on your own computer."""
    body = {"model": os.environ["MODEL_NAME"], "messages": [{"role": "system", "content": STYLE}, {"role": "user", "content": json.dumps({"facts": facts, "note_from_the_owner": note}, ensure_ascii=False)}]}
    ask = urllib.request.Request(os.environ["MODEL_URL"], json.dumps(body).encode(), {"content-type": "application/json", "authorization": f"Bearer {os.environ.get('MODEL_KEY', '')}"})
    with urllib.request.urlopen(ask, timeout=60) as reply:
        return json.load(reply)["choices"][0]["message"]["content"].strip()


# [guide:letter]
def problems(letter: str, facts: dict, note: str = "") -> list[str]:
    """A letter with a number that is not in the facts is thrown away. It finds invented numbers, not every untruth: a person still reads it."""
    known = set(re.findall(r"\d+", json.dumps(facts, ensure_ascii=False) + note))
    found = [f"the number {n} is not in the facts" for n in dict.fromkeys(re.findall(r"\d+", letter)) if n not in known]
    if re.search(r"https?://|www\.", letter):
        found.append("it holds a link, and issuers do not open links")
    if not 20 <= len(letter.split()) <= 220:
        found.append("it is too short or too long")
    return found


def write(facts: dict, note: str = "") -> tuple[str, str]:
    if not os.environ.get("MODEL_URL"):
        return plain(facts, note), "the built-in form"
    try:
        letter = ask_model(facts, note)
        if not (wrong := problems(letter, facts, note)):
            return letter, f"the model {os.environ['MODEL_NAME']}"
        return plain(facts, note), f"the built-in form, because of the model's letter: {'; '.join(wrong)}"
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError) as e:
        return plain(facts, note), f"the built-in form, because the model did not answer ({type(e).__name__})"
# [/guide:letter]
