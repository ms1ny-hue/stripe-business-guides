"""The questions of the guide, as OpenSearch queries. Every number on the page comes out of these too."""
from __future__ import annotations

import math

from opensearchpy import OpenSearch

from .rows import CODES
from .store import ALIAS

FAILED = {"filter": {"term": {"status": "failed"}}}
DAY = 86400


def term(**fields) -> list[dict]:
    return [{"term": {k: v}} for k, v in fields.items()]


def count(client: OpenSearch, filters: list[dict], index: str = ALIAS) -> int:
    return client.count(index=index, body={"query": {"bool": {"filter": filters}}})["count"]


def people(client: OpenSearch, filters: list[dict], index: str = ALIAS) -> int:
    body = {"size": 0, "query": {"bool": {"filter": filters}}, "aggs": {"n": {"cardinality": {"field": "email", "precision_threshold": 40000}}}}
    return client.search(index=index, body=body)["aggregations"]["n"]["value"]


# [guide:testing]
def hot_hours(client: OpenSearch, tries: int = 20, refused: float = 0.7, index: str = ALIAS) -> list[int]:
    """Hours with many tries, most of them refused. Your own retries look the same, so they are left out."""
    body = {
        "size": 0,
        "query": {"bool": {"must_not": term(kind="renewal")}},
        "aggs": {"hour": {
            "date_histogram": {"field": "at", "fixed_interval": "1h", "min_doc_count": tries},
            "aggs": {
                "failed": FAILED,
                "hot": {"bucket_selector": {
                    "buckets_path": {"all": "_count", "failed": "failed>_count"},
                    "script": f"params.failed / params.all >= {refused}",
                }},
            },
        }},
    }
    hours = client.search(index=index, body=body)["aggregations"]["hour"]["buckets"]
    return [int(h["key"]) // 1000 for h in hours]
# [/guide:testing]


def testing_nights(client: OpenSearch, index: str = ALIAS) -> list[dict]:
    """Joins neighbouring hot hours, and keeps the amount that the script used."""
    nights: list[list[int]] = []
    for h in hot_hours(client, index=index):
        if nights and h - nights[-1][1] <= 3600:
            nights[-1][1] = h
        else:
            nights.append([h, h])
    found = []
    for a, b in nights:
        window = [{"range": {"at": {"gte": a, "lt": b + 3600}}}]
        body = {"size": 0, "query": {"bool": {"filter": window}}, "aggs": {"amount": {"terms": {"field": "cents", "size": 1}, "aggs": {"failed": FAILED, "first": {"min": {"field": "at"}}, "last": {"max": {"field": "at"}}}}}}
        top = client.search(index=index, body=body)["aggregations"]["amount"]["buckets"][0]
        found.append({"window": window, "cents": top["key"], "tries": top["doc_count"], "went_through": top["doc_count"] - top["failed"]["doc_count"], "from": int(top["first"]["value"]) // 1000, "to": int(top["last"]["value"]) // 1000})
    return found


def turned_bad(client: OpenSearch, nights: list[dict], each: int = 10, points: float = 0.25, z_least: float = 5, index: str = ALIAS) -> list[dict]:
    """Card countries whose refusals jumped on a certain day and stayed high."""
    without = [*term(kind="renewal", reason="expired_card")]  # retries of dead cards are a different story
    skip = [{"bool": {"filter": without}}, *({"bool": {"filter": [*n["window"], *term(cents=n["cents"])]}} for n in nights)]
    body = {"size": 0, "query": {"bool": {"must_not": skip}}, "aggs": {"country": {"terms": {"field": "country", "size": 250, "min_doc_count": 2 * each}, "aggs": {"day": {"date_histogram": {"field": "at", "calendar_interval": "1d", "min_doc_count": 1}, "aggs": {"failed": FAILED}}}}}}
    found = []
    for c in client.search(index=index, body=body)["aggregations"]["country"]["buckets"]:
        days = [(int(b["key"]) // 1000, b["doc_count"], b["failed"]["doc_count"]) for b in c["day"]["buckets"]]
        n, f = sum(d[1] for d in days), sum(d[2] for d in days)
        n1 = f1 = 0
        best = None
        for start, tries, failed in days:
            n2 = n - n1
            if n1 >= each and n2 >= each and 0 < f < n:
                before, after, p = f1 / n1, (f - f1) / n2, f / n
                z = (after - before) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
                if best is None or z > best["z"]:
                    best = {"country": c["key"], "z": z, "day": start, "before": before, "after": after}
            n1, f1 = n1 + tries, f1 + failed
        if best and best["z"] >= z_least and best["after"] - best["before"] >= points:
            found.append(best | _reason(client, best, index))
    return sorted(found, key=lambda x: -x["z"])


def _reason(client: OpenSearch, turn: dict, index: str) -> dict:
    where = term(country=turn["country"], status="failed")
    body = {"size": 0, "query": {"bool": {"filter": [*where, {"range": {"at": {"gte": turn["day"]}}}]}}, "aggs": {"r": {"terms": {"field": "reason", "size": 1}}}}
    reason = client.search(index=index, body=body)["aggregations"]["r"]["buckets"][0]["key"]
    since = [*where, *term(reason=reason), {"range": {"at": {"gte": turn["day"] - 3 * DAY}}}]  # it may have begun a little earlier
    first = client.search(index=index, body={"size": 1, "query": {"bool": {"filter": since}}, "sort": [{"at": "asc"}]})["hits"]["hits"][0]["_source"]["at"]
    return {"reason": reason, "tries": count(client, since, index), "people": people(client, since, index), "first": first, "unpaid": still_unpaid(client, since, index)}


# [guide:deadcards]
def dead_cards(client: OpenSearch, least: int = 3, index: str = ALIAS) -> list[dict]:
    """Cards that can only fail, and that were charged again and again."""
    never = ["expired_card", *(code for code, c in CODES.items() if c["lane"] == "stop")]
    body = {
        "size": 0,
        "query": {"bool": {"filter": [*term(status="failed"), {"terms": {"reason": never}}]}},
        "aggs": {"card": {
            "terms": {"field": "card", "size": 5000, "min_doc_count": least},
            "aggs": {"last": {"top_hits": {"size": 1, "sort": [{"at": "desc"}]}}},
        }},
    }
    buckets = client.search(index=index, body=body)["aggregations"]["card"]["buckets"]
    return [{"tries": b["doc_count"], **b["last"]["hits"]["hits"][0]["_source"]} for b in buckets]
# [/guide:deadcards]


def still_unpaid(client: OpenSearch, filters: list[dict], index: str = ALIAS) -> int:
    """How many of these customers have no later payment that worked? One page of 1,000 customers at a time."""
    n, after = 0, None
    while True:
        source = {"size": 1000, "sources": [{"email": {"terms": {"field": "email"}}}]} | ({"after": after} if after else {})
        page = client.search(index=index, body={"size": 0, "query": {"bool": {"filter": filters}}, "aggs": {"who": {"composite": source, "aggs": {"last": {"max": {"field": "at"}}}}}})["aggregations"]["who"]
        if not page["buckets"]:
            return n
        last = {b["key"]["email"]: b["last"]["value"] for b in page["buckets"]}
        paid = client.search(index=index, body={"size": 0, "query": {"bool": {"filter": [*term(status="succeeded"), {"terms": {"email": list(last)}}]}}, "aggs": {"who": {"terms": {"field": "email", "size": len(last)}, "aggs": {"last": {"max": {"field": "at"}}}}}})["aggregations"]["who"]["buckets"]
        done = {b["key"] for b in paid if b["last"]["value"] > last[b["key"]]}
        n, after = n + len(last) - len(done), page.get("after_key")
