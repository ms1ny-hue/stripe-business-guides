"""Sends the real library's requests to stripe-mock, Stripe's own test server. It checks their form. It holds no real data.

docker run --rm -p 12111:12111 stripe/stripe-mock
STRIPE_MOCK=http://localhost:12111 python -m pytest tests/test_stripe_requests.py
"""
import os
from datetime import date

import pytest
from deposit_check.stripe_source import KEEP, SandboxStripe

stripe = pytest.importorskip("stripe")
MOCK = os.environ.get("STRIPE_MOCK")
pytestmark = pytest.mark.skipif(not MOCK, reason="set STRIPE_MOCK to run this")


def test_our_requests_are_accepted():
    source = SandboxStripe("sk_test_123", stripe.StripeClient("sk_test_123", base_addresses={"api": MOCK}))
    payouts = source.payouts(date(2026, 12, 7), date(2026, 12, 14))
    assert payouts and isinstance(payouts[0]["amount"], int) and payouts[0]["ready"]
    assert source.payout(payouts[0]["id"])["currency"] == "usd"
    lines = source.lines(payouts[0]["id"])
    assert lines and set(lines[0]) == set(KEEP) and lines[0]["amount"] - lines[0]["fee"] == lines[0]["net"]
