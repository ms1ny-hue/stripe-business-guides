"""Sends our Stripe requests to stripe-mock, Stripe's own test server, which checks their form. It knows nothing about money.

    docker run --rm -p 12111:12111 stripe/stripe-mock    and    STRIPE_MOCK=http://localhost:12111 pytest
"""
import os

import pytest

from margin.guard import Guard
from margin.meter import send_day
from margin.stripe_money import read_money

pytestmark = pytest.mark.skipif("STRIPE_MOCK" not in os.environ, reason="no stripe-mock running")


@pytest.fixture
def client():
    from stripe import StripeClient

    return StripeClient("sk_test_123", base_addresses={"api": os.environ["STRIPE_MOCK"]})


def test_reading_the_balance_and_the_invoices(client):
    read_money(client, 1_795_000_000, 1_797_000_000)


def test_sending_usage(client, tmp_path):
    guard = Guard(tmp_path / "m.db")
    guard.settle(guard.reserve("cus_a", ("m", 1), ("m", 1), now=1_795_996_799).call_id, 1)
    assert send_day(client, guard, "2026-11-29", now=1_795_996_799 + 86400) == ["ai_answers-2026-11-29-cus_a"]
