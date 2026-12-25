"""Deletes records.   python forget.py someone@example.com   or   python forget.py --older-than 400"""
import sys

from declines.store import connect, forget

if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--older-than" and args[1].isdigit():
        print(forget(connect(), older_than_days=int(args[1])), "records deleted")
    elif len(args) == 1 and "@" in args[0]:
        print(forget(connect(), email=args[0]), "records deleted")
    else:
        raise SystemExit(__doc__)
