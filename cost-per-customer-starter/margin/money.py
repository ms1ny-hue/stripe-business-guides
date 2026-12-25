"""Money as whole numbers. Payments in cents, AI cost in millionths of a dollar (micros). No floats are added up."""
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

MICROS_PER_CENT = 10_000


def micros(dollars) -> int:
    """Langfuse gives cost as a decimal number of dollars. Turn it into a whole number of millionths."""
    return int((Decimal(str(dollars or 0)) * 1_000_000).quantize(Decimal(1), ROUND_HALF_UP))


def show(cents: float) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) / 100:,.2f}"


def month_range(month: str) -> tuple[datetime, datetime]:
    """'2026-11' -> the first moment of November and the first moment of December, both in UTC."""
    year, number = (int(x) for x in month.split("-"))
    start = datetime(year, number, 1, tzinfo=UTC)
    return start, datetime(year + number // 12, number % 12 + 1, 1, tzinfo=UTC)


# [guide:spread]
def cents_in(net: int, paid_from: int, paid_to: int, start: int, end: int) -> int:
    """The part of a payment that belongs to [start, end). A yearly plan paid in January also pays for June.

    Times are Unix seconds. The parts of one payment always add up to the payment, to the cent.
    """
    if paid_to <= paid_from:  # a single purchase: it belongs to the moment it was paid
        return net if start <= paid_from < end else 0

    def until(t: int) -> int:
        done = min(max(t, paid_from), paid_to) - paid_from
        return round(Decimal(net) * done / (paid_to - paid_from))

    return until(end) - until(start)
# [/guide:spread]
