from datetime import UTC, datetime

import pytest

from margin.money import cents_in, micros, month_range
from margin.stand_ins import FakeStripe
from margin.stripe_money import LiveKey, read_money, sandbox_client

T = lambda *a: int(datetime(*a, tzinfo=UTC).timestamp())  # noqa: E731
NOV = tuple(int(x.timestamp()) for x in month_range("2026-11"))


def test_micros_from_decimal_dollars():
    assert [micros(x) for x in (0.1, "0.2", None, 1.6, 0.0000004)] == [100_000, 200_000, 0, 1_600_000, 0]


def test_month_range_at_the_end_of_a_year():
    start, end = month_range("2026-12")
    assert (start, end) == (datetime(2026, 12, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC))


@pytest.mark.parametrize("net", [58800, 100, 1, 4728, -4728, 33333])
def test_a_yearly_payment_is_spread_and_adds_up_to_the_cent(net):
    start, end = T(2026, 1, 15), T(2027, 1, 15)
    months = [cents_in(net, start, end, *(int(x.timestamp()) for x in month_range(f"{2026 + i // 12}-{i % 12 + 1:02}"))) for i in range(13)]
    assert sum(months) == net
    assert max(months[1:-1]) - min(months[1:-1]) <= abs(net) // 100 + 2


def test_monthly_plan_counts_in_its_own_month_after_the_fee():
    shop = FakeStripe()
    shop.pay("cus_a", 4900, NOV[0] + 60, NOV)
    assert read_money(shop, *NOV).by_customer == {"cus_a": 4728}


def test_a_period_from_the_15th_is_split_over_two_months():
    shop = FakeStripe()
    shop.pay("cus_a", 4900, T(2026, 10, 16), (T(2026, 10, 16), T(2026, 11, 16)))
    oct_, nov = (read_money(shop, *(int(x.timestamp()) for x in month_range(m))).by_customer["cus_a"] for m in ("2026-10", "2026-11"))
    assert oct_ + nov == 4728 and abs(nov - 4728 * 15 / 31) < 1


def test_yearly_plan_paid_in_january_still_pays_for_november():
    shop = FakeStripe()
    shop.pay("cus_year", 49000, T(2026, 1, 1), (T(2026, 1, 1), T(2027, 1, 1)))
    assert 3800 < read_money(shop, *NOV).by_customer["cus_year"] < 4000


def test_refund_in_december_takes_november_back():
    shop = FakeStripe()
    charge = shop.pay("cus_a", 4900, NOV[0], NOV)
    shop.give_back(charge, 4900, T(2026, 12, 4))
    assert read_money(shop, *NOV).by_customer == {"cus_a": -172}  # the fee does not come back


def test_dispute_takes_the_money_and_a_fee():
    shop = FakeStripe()
    shop.give_back(shop.pay("cus_a", 4900, NOV[0], NOV), 4900, NOV[0] + 86400, "dispute", fee=1500)
    assert read_money(shop, *NOV).by_customer == {"cus_a": 4728 - 6400}


def test_what_belongs_to_nobody_is_shown_and_not_shared_out():
    shop = FakeStripe()
    shop.pay(None, 1000, NOV[0] + 5)
    shop.fee(250, NOV[0] + 9)
    shop.fee(999_00, NOV[0] + 9, "payout")
    shop.fee(-5000, NOV[0] + 9, "topup")
    shop.pay("cus_eur", 4900, NOV[0] + 5, currency="eur")
    money = read_money(shop, *NOV)
    assert (money.by_customer, money.nobody, money.fees, money.currencies, money.unsorted) == ({}, 941, -250, {"eur": 4728}, {"topup": 5000})


def test_one_time_sale_on_the_edge_of_the_month():
    shop = FakeStripe()
    shop.pay("cus_a", 1000, NOV[1] - 1)
    shop.pay("cus_b", 1000, NOV[1])
    assert set(read_money(shop, *NOV).by_customer) == {"cus_a"}


@pytest.mark.parametrize("key", ["sk_live_" + "x" * 8, "rk_live_" + "x" * 8, "pk_test_x", ""])
def test_live_and_odd_keys_are_refused(key):
    with pytest.raises(LiveKey):
        sandbox_client(key)
