"""Two alerts that OpenSearch runs by itself, with its Alerting plugin."""
from __future__ import annotations

from opensearchpy import OpenSearch

from .store import ALIAS

FAILED = {"filter": {"term": {"status": "failed"}}}


def since(minutes: int) -> dict:
    # Only what was tried in the last minutes. OpenSearch fills in period_end at every run.
    return {"range": {"at": {"gt": "{{period_end}}||-%dm" % minutes, "lte": "{{period_end}}", "format": "epoch_millis"}}}


# [guide:alert]
def card_testing(index: str = ALIAS, tries: int = 20, refused: float = 0.7) -> dict:
    """Every 5 minutes: were there many tries in the last 15, and were most of them refused?"""
    query = {
        "size": 0, "track_total_hits": True,
        "query": {"bool": {"filter": [since(15)], "must_not": [{"term": {"kind": "renewal"}}]}},
        "aggs": {"failed": FAILED},
    }
    rule = (
        "def all = ctx.results[0].hits.total.value;"
        "def bad = ctx.results[0].aggregations.failed.doc_count;"
        f"return all >= {tries} && bad >= {refused} * all"
    )
    return {
        "type": "monitor", "monitor_type": "query_level_monitor", "enabled": True,
        "name": "Someone may be testing stolen cards",
        "schedule": {"period": {"interval": 5, "unit": "MINUTES"}},
        "inputs": [{"search": {"indices": [index], "query": query}}],
        "triggers": [{"query_level_trigger": {
            "name": "many tries, most refused", "severity": "1", "actions": [],
            "condition": {"script": {"source": rule, "lang": "painless"}},
        }}],
    }
# [/guide:alert]


def country_fails(index: str = ALIAS, tries: int = 10, refused: float = 0.5) -> dict:
    """Every hour, per card country: were half of the last day's tries refused?"""
    query = {
        "size": 0,
        "query": {"bool": {"filter": [since(24 * 60)], "must_not": [{"term": {"kind": "renewal"}}]}},
        "aggs": {"by_country": {"composite": {"size": 250, "sources": [{"country": {"terms": {"field": "country"}}}]}, "aggs": {"failed": FAILED}}},
    }
    return {
        "type": "monitor", "name": "Cards from one country are being refused", "monitor_type": "bucket_level_monitor", "enabled": True,
        "schedule": {"period": {"interval": 1, "unit": "HOURS"}},
        "inputs": [{"search": {"indices": [index], "query": query}}],
        "triggers": [{"bucket_level_trigger": {"name": "half refused", "severity": "2", "actions": [], "condition": {
            "parent_bucket_path": "by_country", "buckets_path": {"all": "_count", "failed": "failed>_count"},
            "script": {"source": f"params.all >= {tries} && params.failed >= {refused} * params.all", "lang": "painless"}}}}],
    }


def create(client: OpenSearch, monitor: dict) -> str:
    return client.transport.perform_request("POST", "/_plugins/_alerting/monitors", body=monitor)["_id"]


def try_now(client: OpenSearch, monitor_id: str) -> dict:
    """Runs the check once, now. It sends nothing."""
    return client.transport.perform_request("POST", f"/_plugins/_alerting/monitors/{monitor_id}/_execute", params={"dryrun": "true"})


def delete(client: OpenSearch, monitor_id: str) -> None:
    client.transport.perform_request("DELETE", f"/_plugins/_alerting/monitors/{monitor_id}")
