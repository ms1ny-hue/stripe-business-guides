"""gather -> draft -> ask a person (stops, for days if needed) -> send one answer, or give the money back."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import letter, rules
from .gateway import OPEN, now

MAX_BYTES, KINDS = 4_500_000, (".pdf", ".png", ".jpg", ".jpeg")  # Stripe: PDF, JPEG or PNG, 4.5 MB for all files together


class Case(TypedDict, total=False):
    dispute_id: str
    facts: dict
    letter: str
    written_by: str
    decision: dict
    note: str
    result: str


def day(seconds: int) -> str:
    d = datetime.fromtimestamp(seconds, timezone.utc)
    return f"{d:%B} {d.day}, {d:%Y, %H:%M} UTC"


def seal(facts: dict, text: str) -> str:
    """One short code for everything that would be sent: change a word, a page or the amount, and the code changes."""
    return hashlib.sha256(json.dumps([facts, text], sort_keys=True).encode()).hexdigest()[:16]


def build(stripe, orders: dict, files: Path, checkpointer, hourly: float = 30, minutes: float = 30):
    def facts_now(dispute_id: str) -> dict:
        d = stripe.get(dispute_id); o = orders[d["charge"]]; proof, not_sent, total = [], [], 0
        for p in rules.pieces_for(d["reason"], o["sale"]):
            if not (got := o["proof"].get(p["id"])):
                continue
            if p["field"] in {x["field"] for x in proof}:
                not_sent.append(f"{p['label']} (Stripe takes one piece per type: combine it with the other one)"); continue
            item = {k: p[k] for k in ("id", "label", "short", "field", "direct")} | got
            if "file" in got:
                raw = (files / got["file"]).read_bytes(); total += len(raw); item["sha256"] = hashlib.sha256(raw).hexdigest()
                if not got["file"].lower().endswith(KINDS):
                    raise ValueError(f"{got['file']}: only PDF, JPEG and PNG files")
            proof.append(item)
        if total > MAX_BYTES:
            raise ValueError("The files are larger than 4.5 MB together")
        inquiry = d["status"].startswith("warning")
        need = 0 if inquiry else rules.break_even(d["amount"] / 100, minutes, hourly)  # a question from the bank always deserves an answer
        what, why = rules.advice(d["reason"], o["sale"], {p["id"] for p in proof}, o["customer_is_right"], need)
        reason = rules.RULES["reasons"].get(d["reason"], rules.RULES["reasons"]["general"])
        return {"dispute": d["id"], "charge": d["charge"], "inquiry": inquiry, "cents": d["amount"], "amount": f"{d['amount'] / 100:,.2f} {d['currency'].upper()}",
                "due_by": d["due_by"], "due": day(d["due_by"]), "claim": reason["label"], "what": o["what"], "customer": o["customer"], "paid_on": o["paid_on"], "events": o["events"],
                "pieces": proof, "not_sent": not_sent, "advice": what, "why": why, "needed_chance": round(need, 3)}

    def gather(case: Case) -> Case:
        return {"facts": facts_now(case["dispute_id"])}

    def draft(case: Case) -> Case:
        text, by = letter.write({k: case["facts"][k] for k in ("customer", "amount", "paid_on", "what", "events", "pieces", "claim")}, case.get("note", ""))
        return {"letter": text, "written_by": by}

    # [guide:ask]
    def ask_person(case: Case) -> Case:
        # Nothing else belongs in this node. LangGraph runs it again from the top when the answer comes,
        # so an email or a payment above interrupt() would happen twice.
        answer = interrupt({"facts": case["facts"], "letter": case["letter"], "written_by": case["written_by"], "seal": seal(case["facts"], case["letter"])})
        return {"decision": answer, "note": answer.get("note", "") if isinstance(answer, dict) else ""}

    def after_the_answer(case: Case) -> str:
        a = case["decision"] if isinstance(case["decision"], dict) else {}
        if a.get("seal") != seal(case["facts"], case["letter"]) or not a.get("who"):
            return "ask_person"  # an answer to another version, or from nobody: ask again
        return {"fight": "send", "give_back": "close", "change": "draft"}.get(a.get("say"), "ask_person")
    # [/guide:ask]

    # [guide:send]
    def send(case: Case) -> Case:
        approved = case["decision"]["seal"]
        d = stripe.get(case["dispute_id"])  # ask Stripe again: days may have passed since the yes
        if d["answers"]:
            return {"result": "sent" if d["seal"] == approved else "answered_elsewhere"}  # a crash after sending ends here
        if d["status"] not in OPEN:
            return {"result": "already_closed"}
        if now() >= d["due_by"]:
            return {"result": "too_late"}
        fresh = facts_now(case["dispute_id"])
        if seal(fresh, case["letter"]) != approved:
            return {"result": "changed", "facts": fresh}  # another amount, another file: the old yes does not count
        evidence = {p["field"]: stripe.upload(files / p["file"]) if "file" in p else p["text"] for p in fresh["pieces"]}
        evidence["uncategorized_text"] = "\n".join(x for x in (evidence.get("uncategorized_text"), case["letter"]) if x)
        crash("before")  # only the tests use these two lines
        stripe.answer(case["dispute_id"], evidence, approved)
        crash("after")
        return {"result": "sent"}
    # [/guide:send]

    def close(case: Case) -> Case:
        if case["facts"]["inquiry"]:
            return {"result": "refund_it_in_stripe"}  # nothing was taken yet, so giving back means a full refund, and that is a step of its own
        d = stripe.get(case["dispute_id"])
        if d["status"] == "lost":
            return {"result": "given_back"}
        if d["status"] not in OPEN or d["answers"]:
            return {"result": "already_closed"}
        if d["amount"] != case["facts"]["cents"]:
            return {"result": "changed", "facts": facts_now(case["dispute_id"])}
        crash("before"); stripe.close(case["dispute_id"]); crash("after")
        return {"result": "given_back"}

    # [guide:graph]
    g = StateGraph(Case)
    for name, node in {"gather": gather, "draft": draft, "ask_person": ask_person, "send": send, "close": close}.items():
        g.add_node(name, node)
    g.add_edge(START, "gather")
    g.add_edge("gather", "draft")
    g.add_edge("draft", "ask_person")
    g.add_conditional_edges("ask_person", after_the_answer, ["ask_person", "draft", "send", "close"])
    for name in ("send", "close"):  # reached only through a person's answer
        g.add_conditional_edges(name, lambda case: "draft" if case["result"] == "changed" else END, ["draft", END])
    return g.compile(checkpointer=checkpointer)
    # [/guide:graph]


def crash(where: str) -> None:
    """Pulls the plug in the middle of sending, for the tests."""
    if os.environ.get("DESK_CRASH") == where:
        os._exit(9)
