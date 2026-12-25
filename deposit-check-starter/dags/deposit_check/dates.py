"""Business days, with the days on which US Federal Reserve banks are closed."""
from datetime import date, timedelta


def _nth(year, month, weekday, n):
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def bank_holidays(year):
    last_monday_in_may = max(date(year, 5, d) for d in range(25, 32) if date(year, 5, d).weekday() == 0)
    fixed = [date(year, 1, 1), date(year, 6, 19), date(year, 7, 4), date(year, 11, 11), date(year, 12, 25)]
    # On a Sunday, the banks close on Monday. On a Saturday, they stay open on Friday.
    fixed = [d + timedelta(days=1) if d.weekday() == 6 else d for d in fixed]
    return {*fixed, _nth(year, 1, 0, 3), _nth(year, 2, 0, 3), last_monday_in_may, _nth(year, 9, 0, 1), _nth(year, 10, 0, 2), _nth(year, 11, 3, 4)}


def is_business_day(day):
    return day.weekday() < 5 and day not in bank_holidays(day.year)


def add_business_days(day, count):
    while count > 0 or not is_business_day(day):
        day += timedelta(days=1)
        if is_business_day(day):
            count -= 1
    return day
