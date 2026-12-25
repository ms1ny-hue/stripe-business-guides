"""Takes the good shop's five safety rules away, one or more at a time, and runs every storm again.

    python prove.py                 each rule alone
    python prove.py all             all 32 combinations (a few minutes), written to results/rules.json
"""
import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

import storms

HERE = Path(__file__).parent
# What each rule is, and the lines that go when it goes: (file, text, replacement)
RULES = {
    "seal": ("Check Stripe's signature", [
        ("shop/app.py", "event = stripe.Webhook.construct_event(body, stripe_signature, config.webhook_secret)", "event = stripe.Event.construct_from(__import__('json').loads(body), None)"),
    ]),
    "ask": ("Ask Stripe before you deliver", [
        # Believe whoever rang: keep what the message or the page said, and deliver from that.
        ("shop/book.py", 'create index if not exists', "create table if not exists told (session_id text primary key, said text);\ncreate index if not exists"),
        ("shop/book.py", "def finish(", "def tell(db, session_id, said):\n    db.execute('insert or replace into told values (?, ?)', (session_id, said))\n\n\ndef finish("),
        ("shop/app.py", '        book.note(db(), event.data.object.id, "message")', '        book.tell(db(), event.data.object.id, body.decode())\n        book.note(db(), event.data.object.id, "message")'),
        ("shop/app.py", "def thanks(session_id: str):", "def thanks(session_id: str, email: str = '', item: str = ''):"),
        ("shop/app.py", "            client.v1.checkout.sessions.retrieve(session_id)", "            book.tell(db(), session_id, __import__('json').dumps({'data': {'object': {'id': session_id, 'object': 'checkout.session', 'customer_details': {'email': email}, 'metadata': {'item': item}}}}))"),
        ("shop/nightly.py", "        if book.note(", "        book.tell(db, session.id, __import__('json').dumps({'data': {'object': session.to_dict()}}, default=str))\n        if book.note("),
        ("shop/worker.py", '        session = client.v1.checkout.sessions.retrieve(\n            order["session_id"], {"expand": ["payment_intent.latest_charge"]})', "        said = __import__('json').loads(db.execute('select said from told where session_id = ?', (order['session_id'].split('#')[0],)).fetchone()['said'])\n        session = stripe.checkout.Session.construct_from(said['data']['object'], None)"),
        ("shop/worker.py", 'if session.payment_status == "unpaid":', "if False:"),
        ("shop/worker.py", "if fully_refunded(session):", "if False:"),
    ]),
    "one_row": ("Keep one row per order", [
        ("shop/book.py", '        (session_id, now, heard_from, now),', "        (f'{session_id}#{time.time_ns()}', now, heard_from, now),"),
        ("shop/worker.py", '    if order is None:\n        return None\n', "    if order is None:\n        return None\n    row_id = order['session_id']\n"),
        ("shop/worker.py", "book.finish(db, session.id,", "book.finish(db, row_id,"),
        ("shop/worker.py", 'book.later(db, session.id,', "book.later(db, row_id,"),
        ("shop/worker.py", 'sessions.retrieve(\n            order["session_id"],', "sessions.retrieve(\n            order[\"session_id\"].split('#')[0],"),
        ("shop/app.py", "    state = book.state_of(db(), session_id)", "    state = None"),
    ]),
    "label": ("Use the same label on every try", [
        ("shop/worker.py", '"Idempotency-Key": f"order-{session.id}"', "\"Idempotency-Key\": __import__('uuid').uuid4().hex"),
    ]),
    "nightly": ("Compare with Stripe every night", [
        ("shop/nightly.py", "    found = check(db, stripe_client(config), args.days)", "    found = []"),
    ]),
}


def without(rules, folder: str) -> Path:
    """A copy of the shop with these rules taken out. Fails loudly if a line is not where we expect it."""
    town = Path(folder) / "town"
    shutil.copytree(HERE, town, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", "*.db*", "results"))
    for rule in (r for r in RULES if r in rules):  # always in the same order
        for file, text, instead in RULES[rule][1]:
            path = town / file
            code = path.read_text()
            if text not in code:
                if rule == "one_row" and "sessions.retrieve(" in text and "ask" in rules:
                    continue  # that line is already gone
                raise SystemExit(f"{rule}: this line is not in {file} any more: {text[:60]}")
            path.write_text(code.replace(text, instead))
    return town


def run(gone, storm) -> dict:
    with tempfile.TemporaryDirectory(prefix="rules-") as folder:
        town = without(gone, folder)
        here, r = storms.Town, None

        class Elsewhere(here):
            cwd = town
        r = storms.one("good", storm, Elsewhere)
    return {"gone": list(gone), "storm": storm, "verdict": r["verdict"], "got": r["got"]}


def main():
    names, jobs = list(RULES), []
    sets = [(r,) for r in names] if "all" not in sys.argv else [c for n in range(6) for c in combinations(names, n)]
    part = next((a for a in sys.argv if a.startswith("part=")), None)  # part=1/4 runs a quarter
    if part:
        i, n = map(int, part[5:].split("/"))
        sets = sets[i - 1::n]
    jobs = [(g, s) for g in sets for s in storms.STORMS]
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda j: run(*j), jobs))
    for gone in sets:
        bad = [f"{r['storm']}: {r['verdict']}" for r in rows if tuple(r["gone"]) == gone and r["verdict"] != "ok"]
        print(f"without {', '.join(gone) or 'nothing'}: {'; '.join(bad) or 'every customer got what they paid for'}")
    if "all" in sys.argv:
        out = HERE / f"results/rules{'' if not part else '-' + part[5:].replace('/', 'of')}.json"
        out.write_text(json.dumps(rows) + "\n")


if __name__ == "__main__":
    main()
