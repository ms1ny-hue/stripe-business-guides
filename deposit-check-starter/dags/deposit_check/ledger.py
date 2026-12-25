"""What the job remembers between runs: one small SQLite file. Every write can be repeated without doing harm."""
import json
import sqlite3
from contextlib import contextmanager

TABLES = """
create table if not exists payout (id text primary key, amount integer not null, currency text not null, status text not null,
  arrival text not null, trace_id text, explained text);
create table if not exists line (id text primary key, payout_id text not null, category text not null, net integer not null, source text);
create table if not exists bank_line (id text primary key, day text not null, description text not null, amount integer not null,
  reference text not null, payout_id text unique);
create table if not exists alert (key text primary key, day text not null, text text not null, sent integer not null default 0);
"""


class Ledger:
    def __init__(self, path):
        self.path = str(path)
        with self.open() as db:
            db.executescript(TABLES)

    @contextmanager
    def open(self):
        """One transaction: all of it is saved, or none of it."""
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    # [guide:save]
    def save_payout(self, payout, lines, explained):
        """Run it twice and nothing changes: each row has Stripe's own ID as its key."""
        with self.open() as db:
            db.execute("""insert into payout values (:id, :amount, :currency, :status, :arrival, :trace_id, :explained)
                on conflict (id) do update set amount = excluded.amount, status = excluded.status, arrival = excluded.arrival,
                trace_id = excluded.trace_id, explained = excluded.explained""", {**payout, "explained": json.dumps(explained)})
            db.execute("delete from line where payout_id = ?", (payout["id"],))
            db.executemany("insert or replace into line values (?, ?, ?, ?, ?)",
                           [(x["id"], payout["id"], x["reporting_category"], x["net"], x["source"]) for x in lines])

    def alert(self, key, day, text):
        """The key says what the alert is about. The same problem is written down once, however often the job runs."""
        with self.open() as db:
            db.execute("insert into alert (key, day, text) values (?, ?, ?) on conflict (key) do nothing", (key, day.isoformat(), text))
    # [/guide:save]

    def rows(self, sql, *values):
        with self.open() as db:
            return [dict(r) for r in db.execute(sql, values)]

    def write(self, sql, *values):
        with self.open() as db:
            db.execute(sql, values)
