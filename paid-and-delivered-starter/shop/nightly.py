"""The nightly check: ask Stripe who paid, and write down anyone the book has never heard of.

    python -m shop.nightly --days 7
"""
import argparse
import time

from . import book
from .config import load, stripe_client


# [guide:nightly]
def check(db, client, days: int = 7) -> list[str]:
    """Goes by the payments at Stripe, not by the messages. A message can get lost. A payment does not."""
    found = []
    since = int(time.time()) - days * 86400
    sessions = client.v1.checkout.sessions.list({"status": "complete", "created": {"gte": since}, "limit": 100})
    for session in sessions.auto_paging_iter():
        if book.note(db, session.id, "nightly_check"):
            found.append(session.id)
    return found
# [/guide:nightly]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()
    config = load()
    db = book.open_book(config.db)
    found = check(db, stripe_client(config), args.days)
    print(f"{len(found)} orders were missing from the book. The worker takes them from here.")
    for session_id in found:
        print(f"  {session_id}")
    for order in book.late(db):
        print(f"  LATE: {order['session_id']} {order['state']} after {order['tries']} tries: {order['last_error']}")


if __name__ == "__main__":
    main()
