"""Measures a model on this computer: does it sort 40 questions, word 20 answers without a wrong number, and add up 20 lists?
python bench/bench.py MODEL   Writes bench/results-MODEL.json after every step, so that you can stop and go on."""
import json
import random
import re
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from ask import load  # noqa: E402
from ask.facts import QUESTIONS, period  # noqa: E402
from ask.guard import wrong_numbers  # noqa: E402
from ask.local import Ollama  # noqa: E402
from ask.run import PICK, PICK_RULES, WORD, WORD_RULES, Data  # noqa: E402

TOTAL = {"type": "object", "required": ["total"], "properties": {"total": {"type": "string"}}}  # the total only, no steps on paper
DATA = Data(load.payments(HERE.parent / "data/payments.csv"), load.invoices(HERE.parent / "data/open-invoices.csv"), date(2026, 12, 15))


def cases():
    """20 sets of facts: seven customers for two of the questions, two for refunds, and the four that need no customer."""
    mails = sorted({p.email for p in DATA.payments})
    out = [("charged_twice", m, "this_month") for m in mails[:7]] + [("customer_history", m, "all") for m in mails[5:11]]
    out += [("refund_status", "tom.becker@example.com", "all"), ("refund_status", "priya.nair@example.com", "all")]
    return out + [("who_owes", "", "all"), ("total_sales", "", "this_month"), ("total_sales", "", "last_month"), ("failed_payments", "", "this_month"), ("failed_payments", "", "last_month")]


def lists():
    r = random.Random(3)
    return [[r.randrange(1000, 90000) / 100 for _ in range(10)] for _ in range(20)]


def main(model):
    (HERE / "lists.json").write_text(json.dumps(lists()))
    ai, path = Ollama(model), HERE / f"results-{model.replace(':', '-')}.json"
    res = json.loads(path.read_text()) if path.exists() else {"model": model, "pick": [], "word": [], "sum": []}

    def step(kind, n, work):
        if len(res[kind]) > n:
            return
        t = time.time()
        try:
            row = work()
        except Exception as e:  # noqa: BLE001  a broken answer counts as a wrong one
            row = {"error": f"{type(e).__name__}: {e}"[:200], "ok": False}
        res[kind].append(row | {"seconds": round(time.time() - t, 1)})
        path.write_text(json.dumps(res, indent=1, ensure_ascii=False))

    ai.ask(PICK_RULES, "Who owes us?", PICK)  # loads the model, not measured
    for n, (text, want, span) in enumerate(json.loads((HERE / "questions.json").read_text())):
        def pick():
            got = ai.ask(PICK_RULES, text, PICK)
            return {"text": text, "want": want, "got": got["question"], "period": got["period"], "ok": got["question"] == want and (span is None or got["period"] == span)}
        step("pick", n, pick)
    for n, (name, who, span) in enumerate(cases()):
        def word():
            f = QUESTIONS[name][0](who, DATA, period(span, DATA.today))
            told = f"{f.verdict}\n" + "\n".join(f"{k}: {v}" for k, v in f.lines)
            said = ai.ask(WORD_RULES, told, WORD)["answer"]
            bad = wrong_numbers(said, f.amounts, f.counts, f.days, f.months)
            return {"facts": told, "said": said, "refused": bad, "ok": not bad}
        step("word", n, word)
    for n, amounts in enumerate(lists()):
        def add():
            want, text = round(sum(amounts), 2), ", ".join(f"${a:.2f}" for a in amounts)
            reply = ai.ask("You add up payments for a small business. Answer with the total only, such as $12.30.", f"Add up these payments: {text}", TOTAL)["total"]
            got = float(re.search(r"\d[\d,]*(\.\d+)?", reply).group(0).replace(",", ""))  # some models put other signs in front
            return {"want": want, "got": got, "off": round(got - want, 2), "ok": got == want}
        step("sum", n, add)
    for kind in ("pick", "word", "sum"):
        rows = res[kind]
        times = sorted(r["seconds"] for r in rows)
        print(f"{model:24} {kind:5} {sum(r['ok'] for r in rows)}/{len(rows)} fine, middle time {times[len(times) // 2]} s")


if __name__ == "__main__":
    main(sys.argv[1])
