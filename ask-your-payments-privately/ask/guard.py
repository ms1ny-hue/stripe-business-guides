"""Checks every number in a sentence against the facts. One number that is not there, and the sentence is refused."""
import re
from datetime import date

MONTHS = "january february march april may june july august september october november december".split()
_M = "(" + "|".join(f"{m[:3]}(?:{m[3:]})?" if m != "may" else "may" for m in MONTHS) + r")\.?"
DATES = [
    (re.compile(rf"\b{_M}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}})\b)?", re.I), "mdy"),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_M}(?:,?\s+(\d{{4}})\b)?", re.I), "dmy"),
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "iso"),
]
PLAIN = re.compile(r"(\d{1,3}(,\d{3})+|\d+)(\.\d{1,2})?")  # $1,280.00 is fine, $1.280,00 is not
WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"twice": 2, "both": 2, "triple": 3, "dozen": 12}  # not "double": "no double charge" is a fine sentence
NUMBER = re.compile(r"(?P<cur>[$€£¥]\s?)?(?P<num>\d(?:[\d.,]*\d)?)(?P<after>\s?(?:%|percent\b|dollars?\b|usd\b|cents?\b|k\b|days?\b|times?\b))?", re.I)


MONTH_YEAR = re.compile(rf"\b{_M}\s+(\d{{4}})\b", re.I)


# [guide:guard]
def wrong_numbers(text: str, amounts, counts, days, months=()) -> list[str]:
    """Every number in `text` that the facts do not contain. An empty list means: all numbers are known."""
    bad, rest = [], text
    for pattern, kind in DATES:
        def check(m, kind=kind):
            if not known_day(m, kind, days):
                bad.append(m.group(0))
            return " "  # taken out, so that "December 3" is not read again as the number 3
        rest = pattern.sub(check, rest)
    def check_month(m):
        if (int(m.group(2)), month_number(m.group(1))) not in {*months, *((d.year, d.month) for d in days)}:
            bad.append(m.group(0))
        return " "
    rest = MONTH_YEAR.sub(check_month, rest)
    for m in NUMBER.finditer(rest):
        cur, after = (m["cur"] or "").strip(), (m["after"] or "").strip().lower()
        if not PLAIN.fullmatch(m["num"]):
            bad.append(m.group(0).strip())
            continue
        value = round(float(m["num"].replace(",", "")) * 100)
        if cur == "$" or after in ("dollar", "dollars", "usd") or "." in m["num"]:
            fine = cur in ("", "$") and after not in ("%", "percent", "k") and value in amounts
        else:
            fine = not cur and after in ("", "day", "days", "time", "times") and value % 100 == 0 and value // 100 in counts
        if not fine:
            bad.append(m.group(0).strip())
    for m in re.finditer(r"[a-z]+", rest.lower()):
        if m.group(0) in WORDS and m.group(0) not in ("one", "zero") and WORDS[m.group(0)] not in counts:
            bad.append(m.group(0))
    return bad
# [/guide:guard]


def month_number(name: str) -> int:
    return [x[:3] for x in MONTHS].index(name[:3].lower()) + 1


def known_day(m, kind, days) -> bool:
    if kind == "iso":
        year, month, day = map(int, m.groups())
    else:
        name, day = (m.group(1), m.group(2)) if kind == "mdy" else (m.group(2), m.group(1))
        year, month, day = m.group(3), month_number(name), int(day)
    try:
        return any(d.month == month and d.day == day and (year is None or d.year == int(year)) for d in days) and bool(date(2000, month, day))
    except ValueError:
        return False
