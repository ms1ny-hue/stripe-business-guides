"""Gives Langfuse the prices in margin/prices.py. New prices count only for calls that come in later. Run: python setup_langfuse.py"""
import re

from langfuse import Langfuse

from margin.prices import PRICES


def set_prices(langfuse) -> list[str]:
    have, page = {}, 1
    while True:
        answer = langfuse.api.models.list(page=page, limit=100)
        have.update({m.model_name: m for m in answer.data if not m.is_langfuse_managed})
        if page >= answer.meta.total_pages:
            break
        page += 1
    done = []
    for name, prices in PRICES.items():
        wanted = {kind: float(price / 1_000_000) for kind, price in prices.items()}  # Langfuse wants dollars per single token
        old = have.get(name)
        if old and {k: v.price for k, v in old.prices.items()} == wanted:
            continue
        if old:
            langfuse.api.models.delete(old.id)
        langfuse.api.models.create(model_name=name, match_pattern=f"(?i)^{re.escape(name)}$", unit="TOKENS", pricing_tiers=[{"name": "Standard", "isDefault": True, "priority": 0, "conditions": [], "prices": wanted}])
        done.append(name)
    return done


if __name__ == "__main__":
    print("Prices set for:", ", ".join(set_prices(Langfuse())) or "nothing new")
