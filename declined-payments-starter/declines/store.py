"""The OpenSearch side: what the records look like, how they are written, and how they are deleted."""
from __future__ import annotations

import os
from collections.abc import Iterable

from opensearchpy import OpenSearch, helpers

INDEX = os.environ.get("PAYMENTS_INDEX", "payments-v1")
ALIAS = os.environ.get("PAYMENTS_ALIAS", "payments")

# [guide:mapping]
WORDS = {"type": "text", "analyzer": "words"}
BODY = {
    "settings": {
        "number_of_shards": 1, "number_of_replicas": 0,  # one machine. Use replicas when you have more.
        "analysis": {
            "tokenizer": {"split": {"type": "char_group", "tokenize_on_chars": ["whitespace", "punctuation", "symbol"]}},
            "analyzer": {"words": {"type": "custom", "tokenizer": "split", "filter": ["lowercase"]}},
        },
    },
    "mappings": {
        "dynamic": "strict",  # a new field is an error, so nobody adds personal data by accident
        "properties": {
            "at": {"type": "date", "format": "epoch_second||strict_date"},
            "cents": {"type": "long"}, "blocked": {"type": "boolean"},
            **{f: {"type": "keyword"} for f in ("id", "status", "currency", "reason", "group", "advice", "kind", "country", "brand", "form", "last4", "exp", "card")},
            "name": WORDS, "item": WORDS,
            "email": {"type": "keyword", "fields": {"words": WORDS}},
        },
    },
}
# [/guide:mapping]


def connect() -> OpenSearch:
    url = os.environ.get("OPENSEARCH_URL", "http://127.0.0.1:9200")
    user, password = os.environ.get("OPENSEARCH_USER"), os.environ.get("OPENSEARCH_PASSWORD")
    local = url.split("//", 1)[-1].split(":")[0].split("/")[0] in ("127.0.0.1", "localhost")
    if not url.startswith("https://") and not local:
        raise SystemExit("Refused: payment records must not travel over plain http. Use an https address.")
    return OpenSearch(url, http_auth=(user, password) if user else None, ca_certs=os.environ.get("OPENSEARCH_CA") or None, timeout=30, max_retries=2, retry_on_timeout=True)


def create(client: OpenSearch, index: str = INDEX, alias: str | None = ALIAS) -> None:
    if not client.indices.exists(index=index):
        client.indices.create(index=index, body=BODY)
    if alias:
        client.indices.put_alias(index=index, name=alias)


# [guide:save]
# A payment only moves forward: pending, then succeeded or failed. The number says how far it got.
STEP = {"pending": 1, "succeeded": 2, "failed": 2}


def save(client: OpenSearch, records: Iterable[dict], index: str = INDEX) -> dict:
    """One record per attempt, however often Stripe tells us and in whatever order."""
    actions = (
        {"_index": index, "_id": r["id"], "_source": r, "_version": STEP[r["status"]], "_version_type": "external"}
        for r in records
    )
    seen = {"new": 0, "already_known": 0}
    for ok, result in helpers.streaming_bulk(client, actions, chunk_size=1000, raise_on_error=False):
        answer = result["index"]
        if ok:
            seen["new"] += 1
        elif answer["status"] == 409:  # the same news again, or older news: OpenSearch keeps what it has
            seen["already_known"] += 1
        else:
            raise RuntimeError(f"OpenSearch refused {answer['_id']}: {answer['error']}")
    return seen
# [/guide:save]


def forget(client: OpenSearch, email: str | None = None, older_than_days: int | None = None, index: str = ALIAS) -> int:
    """Deletes one customer's records, or everything older than a number of days."""
    if (email is None) == (older_than_days is None):
        raise ValueError("Give an email or a number of days.")
    query = {"term": {"email": email.lower()}} if email else {"range": {"at": {"lt": f"now-{int(older_than_days)}d", "format": "strict_date"}}}
    return client.delete_by_query(index=index, body={"query": query}, refresh=True, conflicts="proceed")["deleted"]
