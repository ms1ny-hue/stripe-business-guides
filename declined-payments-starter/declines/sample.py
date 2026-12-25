"""5,000 made-up payment attempts at a made-up shop, Fennel & Oak. The same rows every time.

The guide on the website makes the same rows in JavaScript. EXPECTED_HASH proves that both agree.
"""
from __future__ import annotations

import calendar
import hashlib

FIRST = "Grace,Daniel,Maria,Liam,Aisha,Tom,Priya,Noah,Elena,Marcus,Chloe,Kofi,Ingrid,Samuel,Yuki,Olivia,Hassan,Ruth,Pedro,Nadia,Oscar,Leah,Viktor,Amara,Felix,Joan,Diego,Hannah,Ravi,Sofia,Peter,Mei,Anton,Beth,Omar,Clara,Jonas,Tessa,Malik,Rosa".split(",")
LAST = "Bennett,Silva,Kowalski,Nguyen,Harris,Mensah,Larsen,Patel,Moreau,Okoye,Schmidt,Reyes,Turner,Ivanova,Haddad,Fischer,Romero,Clarke,Tanaka,Olsen,Baker,Costa,Murphy,Khan,Weber,Dubois,Singh,Foster,Novak,Hughes,Lopez,Ward,Berg,Chen,Doyle,Rossi,Shah,Price,Lund,Grant".split(",")
ITEMS = [("Cast iron pan", 6400), ("Chef knife", 11900), ("Tea towels, set of 4", 2800), ("Stock pot", 8450), ("Mixing bowls", 5200), ("Oak board", 7600), ("Espresso cups", 3400), ("Gift card", 5000), ("Dinner set", 18900), ("Pepper mill", 4100)]
REASONS = [("generic_decline", 27), ("insufficient_funds", 25), ("do_not_honor", 14), ("incorrect_cvc", 13), ("transaction_not_allowed", 6), ("expired_card", 5), ("processing_error", 4), ("lost_card", 2), ("stolen_card", 2), ("fraudulent", 2)]
COUNTRIES = [("US", 62), ("GB", 14), ("CA", 12), ("DE", 5), ("AU", 4), ("FR", 3)]
BRANDS = [("visa", 55), ("mastercard", 34), ("amex", 11)]
DAY, DAYS, TOTAL = 86400, 91, 5000
START = calendar.timegm((2026, 9, 1, 0, 0, 0))  # September 1 to November 30, 2026
NEW_FORM = START + 49 * DAY + 9 * 3600  # October 20, 09:00: the shop's new payment form
TESTER = START + 72 * DAY + 2 * 3600 + 600  # November 12, 02:10
FIELDS = ["id", "at", "name", "email", "cents", "status", "reason", "kind", "country", "form", "item", "brand", "last4", "exp", "card"]
EXPECTED_HASH = "c633eb5dba796fae93e3047916c162b5887ebba65ba514907a40c656598210a4"
M = 0xFFFFFFFF


def make_payments(seed: int = 20261225) -> list[dict]:
    s, people, rows = seed & M, 0, []

    def u32() -> int:  # a small random generator (mulberry32) that gives the same numbers in any language
        nonlocal s
        s = (s + 0x6D2B79F5) & M
        t = ((s ^ (s >> 15)) * (s | 1)) & M
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & M)) & M
        return (t ^ (t >> 14)) & M

    def rnd(n: int) -> int:
        return u32() * n >> 32

    def pick(a):
        return a[rnd(len(a))]

    def chance(p: int) -> bool:
        return rnd(100) < p

    def weigh(options):
        x = rnd(sum(w for _, w in options))
        for value, w in options:
            if x < w:
                return value
            x -= w

    def person(first=None, last=None) -> dict:
        nonlocal people
        first = first or pick(FIRST)
        last = last or pick(LAST)
        people += 1
        return {"name": f"{first} {last}", "email": f"{first}.{last}{people:04d}@example.com".lower()}

    def new_card(exp=None) -> dict:
        brand, last4 = weigh(BRANDS), f"{rnd(10000):04d}"
        exp = exp or f"{rnd(12) + 1:02d}/{27 + rnd(4)}"
        return {"brand": brand, "last4": last4, "exp": exp, "card": f"card_{rnd(10**6):06d}{people:05d}"}

    def add(at, who, card, cents, item, country, reason="", kind="order", form="card form"):
        rows.append({"at": at, **who, "cents": cents, "status": "failed" if reason else "succeeded", "reason": reason or "", "kind": kind, "country": country, "form": form, "item": item, **card})

    grace, card = person("Grace", "Okafor"), None
    card = new_card()
    t1 = START + 54 * DAY + 18 * 3600 + 1320
    add(t1, grace, card, 8450, "Stock pot", "US", "incorrect_cvc")
    add(t1 + 95, grace, card, 8450, "Stock pot", "US")
    who = person("Daniel", "Okafor")
    add(START + 12 * DAY + 52000, who, new_card(), 2800, "Tea towels, set of 4", "US")
    who = person("Ruth", "Okafor")
    add(START + 80 * DAY + 41000, who, new_card(), 11900, "Chef knife", "CA")

    for m in range(210):  # the coffee box: 210 members, and 41 cards that run out
        who = person()
        dead = 1 if m < 18 else 2 if m < 41 else 9
        card = new_card({1: "09/26", 2: "10/26"}.get(dead))
        country = weigh([("US", 80), ("CA", 20)])
        box = {"cents": 2400, "item": "Coffee box, monthly", "country": country, "kind": "renewal", "form": "saved card"}
        for month, first_day in enumerate((0, 30, 61)):
            at = START + first_day * DAY + 6 * 3600 + rnd(3600)
            if month > dead:
                break
            if month == dead:
                for n in range(4):
                    add(at + n * 3 * DAY, who, card, reason="expired_card", **box)
                break
            if chance(4):
                add(at, who, card, reason="insufficient_funds", **box)
                add(at + 3 * DAY, who, card, **box)
            else:
                add(at, who, card, **box)

    def word() -> str:
        return "".join("abcdefghijklmnopqrstuvwxyz"[rnd(26)] for _ in range(5 + rnd(4)))

    for n in range(412):  # one night: a script tries stolen cards for $1
        first, last, mail = word(), word(), word()
        at = TESTER + n * 6600 // 412 + rnd(12)
        card = new_card()
        country = weigh([("US", 70), ("CA", 10), ("AU", 10), ("FR", 10)])
        reason = "" if n % 37 == 5 else weigh([("generic_decline", 55), ("incorrect_cvc", 25), ("fraudulent", 12), ("lost_card", 8)])
        add(at, {"name": f"{first} {last}", "email": f"{mail}@example.net"}, card, 100, "Gift card", country, reason)

    while len(rows) < TOTAL:  # ordinary orders
        t = START + rnd(DAYS) * DAY + 7 * 3600 + rnd(16 * 3600)
        who, country = person(), weigh(COUNTRIES)
        item, cents = pick(ITEMS)
        card, n = new_card(), 0
        while n < 3 and len(rows) < TOTAL and t < START + DAYS * DAY:
            form = "wallet" if chance(22 if country == "GB" else 30) else "card form"
            stuck = country == "GB" and form == "card form" and t >= NEW_FORM
            reason = "authentication_required" if stuck else weigh(REASONS) if chance(3 if form == "wallet" else 25 if n else 8) else ""
            add(t, who, card, cents, item, country, reason, form=form)
            if not reason or not chance(45):
                break
            t += 60 + rnd(240)
            if reason != "incorrect_cvc":
                card = new_card()
            n += 1

    rows.sort(key=lambda r: (r["at"], r["email"], r["card"]))
    return [{"id": f"py_{i:04d}", **r} for i, r in enumerate(rows, 1)]


def fingerprint(rows: list[dict]) -> str:
    return hashlib.sha256("\n".join("|".join(str(r[f]) for f in FIELDS) for r in rows).encode()).hexdigest()
