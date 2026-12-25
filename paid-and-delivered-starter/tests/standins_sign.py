"""Signs a message the way Stripe describes it. The shop checks it with Stripe's own package."""
import hashlib
import hmac
import time


def sign(body: bytes, secret: str = "whsec_practice", at: int | None = None) -> str:
    at = at or int(time.time())
    return f"t={at},v1={hmac.new(secret.encode(), f'{at}.'.encode() + body, hashlib.sha256).hexdigest()}"
