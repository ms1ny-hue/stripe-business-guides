"""python -m desk demo | inbox | show ID | fight ID SEAL NAME | give-back ID SEAL NAME | open ID | tick | web"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .office import HERE, Office

SAMPLES = [("du_sample_jacket", "ch_sample_jacket", 18000, "product_not_received", 9), ("du_sample_lamp", "ch_sample_lamp", 6400, "product_unacceptable", 12), ("du_sample_template", "ch_sample_template", 900, "fraudulent", 6)]


def show(office: Office, dispute_id: str) -> None:
    v = office.waiting(dispute_id)
    if not v:
        print(f"{dispute_id}: {office.result(dispute_id) or 'unknown'}"); return
    f = v["facts"]
    print(f"\n{dispute_id}  {f['what']}  {f['amount']}\n  They say: {f['claim']}\n  Answer before: {f['due']}\n  The rules say: {f['advice'].replace('_', ' ')}. {f['why']}\n  Letter ({v['written_by']}):\n    {v['letter']}\n  Seal: {v['seal']}")


def main(args: list[str]) -> None:
    folder = Path(os.environ.get("DESK_FOLDER") or HERE / "data"); what, rest = (args or ["help"])[0], args[1:]
    if what == "demo":
        return demo()
    office = Office(folder)
    if what == "samples":
        for d, charge, cents, reason, days in SAMPLES:
            office.stripe.open_dispute(d, charge, cents, reason, days); office.open(d)
        print("Three made-up disputes came in.")
    elif what == "open":
        print("new" if office.open(rest[0]) else "known already")
    elif what == "inbox":
        for (d,) in office.db.execute("select dispute from opened order by at").fetchall():
            show(office, d)
    elif what == "show":
        show(office, rest[0])
    elif what in ("fight", "give-back"):
        print(f"{rest[0]}: {office.decide(rest[0], what.replace('-', '_'), rest[1], ' '.join(rest[2:]))}")
    elif what == "tick":
        office.tick()
    elif what == "web":
        from .web import serve
        serve(office)
    else:
        print(__doc__)


def demo() -> None:
    """Runs the desk in separate processes and pulls the plug in the middle of sending."""
    with tempfile.TemporaryDirectory() as folder:
        def desk(*args, **more):
            r = subprocess.run([sys.executable, "-m", "desk", *args], cwd=HERE, env=os.environ | {"DESK_FOLDER": folder} | more, capture_output=True, text=True)
            print(r.stdout.rstrip()); return r
        print("1. Disputes come in. The desk gathers, checks and drafts. Then it stops."); desk("samples"); desk("show", "du_sample_jacket")
        office = Office(Path(folder)); seal = office.waiting("du_sample_jacket")["seal"]
        print("\n2. Eight days later, in a new process, it still waits. It reminds you once."); later = str(office.stripe.get("du_sample_jacket")["due_by"] - 80000)
        desk("tick", DESK_NOW=later); desk("tick", DESK_NOW=later)
        print("\n3. You say yes. The power goes out right after Stripe got the answer."); r = desk("fight", "du_sample_jacket", seal, "Robin", DESK_NOW=later, DESK_CRASH="after"); print(f"(the process died with code {r.returncode})")
        print("\n4. The next tick picks it up. Stripe says that it has the answer, so nothing goes out again."); desk("tick", DESK_NOW=later); desk("show", "du_sample_jacket")
        print(f"\nAnswers that Stripe's stand-in received: {len(office.stripe.calls('answer'))}")


if __name__ == "__main__":
    main(sys.argv[1:])
