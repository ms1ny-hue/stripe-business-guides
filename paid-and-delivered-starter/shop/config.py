"""Settings, read once from the environment. The shop stops at the start if one is missing or dangerous."""
import os
from dataclasses import dataclass

import stripe


@dataclass(frozen=True)
class Config:
    stripe_key: str
    webhook_secret: str
    api_base: str | None
    delivery_url: str
    db: str
    lease_seconds: float
    first_wait: float
    max_tries: int


def load() -> Config:
    key = os.environ.get("STRIPE_KEY", "")
    if key.startswith(("sk_live_", "rk_live_")):
        raise SystemExit("This is practice code. It refuses live Stripe keys on purpose.")
    if not key.startswith(("sk_test_", "rk_test_")):
        raise SystemExit("Set STRIPE_KEY to a sandbox key. It starts with sk_test_ or rk_test_.")
    secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
    if not secret.startswith("whsec_"):
        raise SystemExit("Set STRIPE_WEBHOOK_SECRET. It starts with whsec_.")
    return Config(
        stripe_key=key,
        webhook_secret=secret,
        api_base=os.environ.get("STRIPE_API_BASE") or None,
        delivery_url=os.environ.get("DELIVERY_URL", "http://127.0.0.1:8100").rstrip("/"),
        db=os.environ.get("SHOP_DB", "shop.db"),
        lease_seconds=float(os.environ.get("LEASE_SECONDS", "60")),
        first_wait=float(os.environ.get("FIRST_WAIT", "5")),
        max_tries=int(os.environ.get("MAX_TRIES", "12")),
    )


def stripe_client(config: Config) -> stripe.StripeClient:
    extra = {"base_addresses": {"api": config.api_base}} if config.api_base else {}
    return stripe.StripeClient(config.stripe_key, max_network_retries=2, **extra)
