"""The steps of one day's check. The Airflow job and run_once.py both call these."""
import csv
import hashlib
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from .dates import add_business_days
from .explain import dollars, explain, in_words

LOOK_BACK_DAYS = 3        # every run looks at the last days again, so one bad night repairs itself
BANK_GRACE = 3            # business days that a deposit may take to show up at the bank
ORDER_GRACE_DAYS = 14     # days after which a paid order must be in some payout. Longer than your payout schedule
WATCH_DAYS = 14           # days in which a "paid" payout is checked again, because it can still fail


class NotReady(Exception):
    """Stripe is still putting the list together. Try again later."""


def find_payouts(source, day):
    return [p["id"] for p in source.payouts(day - timedelta(days=LOOK_BACK_DAYS), day)]


def explain_payout(source, ledger, payout_id, day):
    payout = source.payout(payout_id)
    if payout["ready"] == "in_progress":
        raise NotReady(f"Stripe is still listing what is in {payout_id}")
    if payout["ready"] == "not_applicable":
        ledger.save_payout(payout, [], {"unexplained": payout["amount"]})
        ledger.alert(f"manual:{payout_id}", day, f"{payout_id} ({dollars(payout['amount'])}) was not an automatic payout. Stripe cannot list what is in it. Match it by hand.")
        return f"{payout_id}: a manual or instant payout"
    lines = source.lines(payout_id)
    e = explain(payout, lines)
    ledger.save_payout(payout, lines, e)
    if e["unexplained"] or e["problems"]:
        ledger.alert(f"sum:{payout_id}", day, f"{payout_id}: {dollars(e['unexplained'])} is not explained by its own lines. {'; '.join(e['problems'][:3])}".strip())
    if e["other"]:
        ledger.alert(f"other:{payout_id}", day, f"{payout_id} has lines that this job does not know: {', '.join(e['other'])}. Look them up once and add them to GROUPS.")
    for line in lines:
        if line["reporting_category"] == "dispute":
            ledger.alert(f"dispute:{line['id']}", day, f"A customer disputed a payment ({line['source']}): {dollars(line['net'])} left your balance. Stripe's Dashboard shows the last day to answer.")
    return in_words(payout, e)


def read_bank(ledger, path, day):
    """Adds the bank's lines up to this day. The same line gets the same ID each time, also when two lines look alike."""
    seen = {}
    with open(path, newline="") as f, ledger.open() as db:
        for row in csv.DictReader(f):
            if date.fromisoformat(row["date"]) > day:
                continue
            text = "|".join(row[k].strip() for k in ("date", "description", "amount", "reference"))
            seen[text] = seen.get(text, 0) + 1
            key = hashlib.sha256(f"{text}|{seen[text]}".encode()).hexdigest()[:24]
            db.execute("insert into bank_line (id, day, description, amount, reference) values (?, ?, ?, ?, ?) on conflict (id) do nothing",
                       (key, row["date"], row["description"], int(Decimal(row["amount"].replace(",", "")) * 100), row["reference"].strip()))


# [guide:match]
def match_bank(ledger, day):
    """Finds the bank line for each payout. A line can belong to one payout only."""
    waiting = ledger.rows("""select * from payout where status not in ('failed', 'canceled') and arrival <= ?
        and id not in (select payout_id from bank_line where payout_id is not null) order by arrival, id""", day.isoformat())
    for p in waiting:
        last_try = (date.fromisoformat(p["arrival"]) + timedelta(days=WATCH_DAYS)).isoformat()
        same_reference = ledger.rows("select * from bank_line where payout_id is null and reference != '' and reference = ?", p["trace_id"])
        same_amount = ledger.rows("""select * from bank_line where payout_id is null and amount = ? and day between ? and ?
            and upper(description) like '%STRIPE%' order by day, id""", p["amount"], p["arrival"], last_try)
        found = (same_reference or same_amount or [None])[0]
        late = add_business_days(date.fromisoformat(p["arrival"]), BANK_GRACE)
        if found:
            ledger.write("update bank_line set payout_id = ? where id = ?", p["id"], found["id"])
            if found["amount"] != p["amount"]:
                ledger.alert(f"amount:{p['id']}", day, f"{p['id']}: Stripe sent {dollars(p['amount'])}, the bank shows {dollars(found['amount'])}.")
            if ledger.rows("select 1 from alert where key = ?", f"late:{p['id']}"):
                ledger.alert(f"arrived:{p['id']}", day, f"Good news: {p['id']} reached the bank on {found['day']}.")
        elif day >= late:
            trace = f"Its trace ID, for your bank, is {p['trace_id']}." if p["trace_id"] else "It has no trace ID yet."
            ledger.alert(f"late:{p['id']}", day, f"{p['id']} ({dollars(p['amount'])}) was expected on {p['arrival']} and is not in the bank file. {trace}")
# [/guide:match]


def check_failed(source, ledger, day):
    """A payout can say "paid" and fail days later. So look again at the recent ones."""
    recent = ledger.rows("select id from payout where arrival >= ?", (day - timedelta(days=WATCH_DAYS)).isoformat())
    for row in recent:
        payout = source.payout(row["id"])
        ledger.write("update payout set status = ?, trace_id = ? where id = ?", payout["status"], payout["trace_id"], row["id"])
        if payout["status"] in ("failed", "canceled"):
            ledger.alert(f"failed:{row['id']}", day, f"{row['id']} ({dollars(payout['amount'])}) {payout['status']}. The money is back in your Stripe balance. Check the bank details.")


# [guide:orders]
def check_orders(ledger, path, day):
    """Every order that the shop calls paid must turn up in a payout. This finds sales that nobody paid for."""
    first = ledger.rows("select min(arrival) as day from payout")[0]["day"]
    known = {r["source"] for r in ledger.rows("select source from line where category = 'charge'")}
    with open(path, newline="") as f:
        for order in csv.DictReader(f):
            age = (day - date.fromisoformat(order["date"])).days
            if order["status"] != "paid" or age < ORDER_GRACE_DAYS or order["payment_id"] in known:
                continue
            if first is None or order["date"] < first:
                continue  # older than this ledger, so it may have been paid out before we started
            why = f"payment {order['payment_id']} is in no payout" if order["payment_id"] else "it has no payment at all"
            ledger.alert(f"order:{order['order']}", day, f"Order {order['order']} of {order['date']} (${order['amount']}) is marked paid, but {why}.")
# [/guide:orders]


def send_alerts(ledger, send):
    """Marks an alert as sent only after it went out. After a crash one may go out twice. None gets lost."""
    new = ledger.rows("select * from alert where sent = 0 order by day, key")
    for a in new:
        send(f"[{a['day']}] {a['text']}")
        ledger.write("update alert set sent = 1 where key = ?", a["key"])
    return len(new)


def to_file(path):
    """The sample "sends" alerts to a text file. Put your email or chat tool here."""
    def send(text):
        print(text)
        with open(Path(path), "a") as f:
            f.write(text + "\n")
    return send
