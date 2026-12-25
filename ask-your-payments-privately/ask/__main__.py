"""python -m ask "Was Maria Lopez charged twice?"   Add --practice to try it without Ollama."""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

from . import load, watch
from .local import DEFAULT_MODEL, NotLocal, Ollama, Practice
from .run import Data, answer

SAMPLE = Path(__file__).parent.parent / "data"


def show(a) -> str:
    out = [a.verdict]
    if a.sentence:
        out.append(f"\n  {a.sentence}")
    elif a.refused:
        out.append(f"\n  (The model's sentence was dropped. It used {', '.join(a.refused)}, which is not in the facts.)")
    if a.facts:
        out += ["", f"Counted by the program{f' for {a.customer}' if a.customer else ''}:"] + [f"  {k}: {v}" for k, v in a.facts.lines]
    if a.table:
        wide = [max(len(r[i]) for r in a.table) for i in range(len(a.table[0]))]
        out += [""] + ["  " + "  ".join(c.ljust(w) for c, w in zip(r, wide)).rstrip() for r in a.table]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(prog="ask", description=__doc__)
    p.add_argument("question", nargs="+")
    p.add_argument("--practice", action="store_true", help="simple word rules in place of a model")
    p.add_argument("--facts-only", action="store_true", help="no sentence from the model, only what the program counted")
    p.add_argument("--stripe", action="store_true", help="read a Stripe sandbox with STRIPE_READ_KEY in place of the CSV files")
    p.add_argument("--payments", default=SAMPLE / "payments.csv")
    p.add_argument("--invoices", default=SAMPLE / "open-invoices.csv")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--today", type=date.fromisoformat, help="the sample files use 2026-12-15")
    o = p.parse_args(argv)
    beside = ["ollama"] if os.environ.get("ASK_IN_COMPOSE") == "1" else []
    watch.start(allow=[*beside, *(["api.stripe.com"] if o.stripe else [])])
    try:
        if o.stripe:
            from . import stripe_source
            pay, inv = stripe_source.load(os.environ.get("STRIPE_READ_KEY", ""))
        else:
            pay, inv = load.payments(o.payments), load.invoices(o.invoices)
        today = o.today or (date(2026, 12, 15) if Path(o.payments) == SAMPLE / "payments.csv" and not o.stripe else date.today())
        print(show(answer(" ".join(o.question), Data(pay, inv, today), Practice() if o.practice else Ollama(o.model), not o.facts_only)))
    except (NotLocal, ValueError, OSError) as e:
        sys.exit(f"Stopped. {e}")
    except Exception as e:  # noqa: BLE001  a missing model or a server that is not running
        sys.exit(f"Ollama did not answer: {e}\nIs it running, and did you get the model? See the README. Or add --practice.")
    print(f"\nPlaces this program talked to: {', '.join(sorted(set(watch.seen))) or 'none'}")


if __name__ == "__main__":
    main()
