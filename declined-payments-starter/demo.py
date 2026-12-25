"""Loads the made-up shop into OpenSearch and finds its three problems. No key, no account.

    docker compose up -d --wait
    python demo.py
"""
from datetime import datetime, timezone

from declines import questions as q
from declines.rows import from_charge, to_charge
from declines.sample import make_payments
from declines.store import connect, create, save

INDEX = "payments-demo"


def clock(at: int) -> str:
    return datetime.fromtimestamp(at, timezone.utc).strftime("%B %d, %H:%M")


def report(client, index: str = INDEX) -> dict:
    nights = q.testing_nights(client, index)
    turns = q.turned_bad(client, nights, index=index)
    dead = q.dead_cards(client, index=index)
    tries, failed = q.count(client, [], index), q.count(client, q.term(status="failed"), index)
    known = sum(n["tries"] for n in nights) + sum(t["tries"] for t in turns) + sum(d["tries"] for d in dead)
    known_failed = known - sum(n["went_through"] for n in nights)
    return {"tries": tries, "failed": failed, "nights": nights, "turns": turns, "dead": dead, "rest_tries": tries - known, "rest_failed": failed - known_failed}


def main() -> None:
    client = connect()
    client.indices.delete(index=INDEX, ignore_unavailable=True)
    create(client, INDEX, alias=None)
    records = [from_charge(to_charge(r)) for r in make_payments()]
    print("Loaded once: ", save(client, records, INDEX))
    print("Loaded again:", save(client, records, INDEX), "\n")
    client.indices.refresh(index=INDEX)

    grace = client.search(index=INDEX, body={"query": {"multi_match": {"query": "okafor", "fields": ["name", "email.words"]}}, "sort": [{"at": "asc"}]})["hits"]["hits"]
    print('"okafor" in 5,000 payments:')
    for hit in grace:
        r = hit["_source"]
        print(f"  {clock(r['at'])}  {r['name']:<14} ${r['cents'] / 100:>7.2f}  {r['status']}  {r['reason']}")

    r = report(client)
    print(f"\n{r['failed']:,} of {r['tries']:,} payments failed ({r['failed'] / r['tries']:.1%}).\n")
    for n in r["nights"]:
        print(f"1. Card testing: {n['tries']} tries of ${n['cents'] / 100:.2f} from {clock(n['from'])} to {clock(n['to'])}. {n['went_through']} went through. Refund those.")
    for t in r["turns"]:
        print(f"2. Cards from {t['country']}: {t['before']:.0%} refused before, {t['after']:.0%} after. First seen {clock(t['first'])}. Reason: {t['reason']}. {t['people']} customers, {t['unpaid']} have not paid.")
    dead = r["dead"]
    print(f"3. Dead cards: {len(dead)} cards charged {sum(d['tries'] for d in dead)} times. Worth ${sum(d['cents'] for d in dead) / 100:,.0f} a month. Ask these customers for a new card.")
    print(f"\nWithout those three: {r['rest_failed']} of {r['rest_tries']:,} failed ({r['rest_failed'] / r['rest_tries']:.1%}). Those are ordinary declines.")


if __name__ == "__main__":
    main()
