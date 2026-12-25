"""AI cost per customer from Langfuse, with a check that nothing is missing."""
import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .money import micros

MOST_ROWS = 1000  # Langfuse does not return more customers than this in one answer


@dataclass
class Costs:
    by_customer: dict[str, int]  # micros
    nobody: int = 0  # cost of calls that came without a customer ID
    total: int = 0  # asked for separately, as a control
    no_price: dict[str, int] = field(default_factory=dict)  # model -> calls that used tokens and cost $0
    way: str = "metrics"

    @property
    def missing(self) -> int:
        """Should be about 0. Langfuse adds up floats, so a few millionths of a dollar can differ."""
        return self.total - self.nobody - sum(self.by_customer.values())


def read_costs(langfuse, start: datetime, end: datetime, environment: str | None = None, most_rows: int = MOST_ROWS, exact: bool = False) -> Costs:
    """exact=True reads every single call. Slower, and it cannot count a call twice that arrived twice."""
    only = [{"column": "environment", "operator": "=", "value": environment, "type": "string"}] if environment else []

    # [guide:costs]
    def ask(dimensions, measures=(("totalCost", "sum"),), rows=most_rows):
        query = {
            "view": "observations",
            "metrics": [{"measure": m, "aggregation": a} for m, a in measures],
            "dimensions": [{"field": d} for d in dimensions],
            "filters": only,  # for example only "production", so that your own tests stay out
            "fromTimestamp": start.isoformat(),
            "toTimestamp": (end - timedelta(milliseconds=1)).isoformat(),  # this last moment counts in
            "orderBy": [{"field": f"{measures[0][1]}_{measures[0][0]}", "direction": "desc"}],
            "config": {"row_limit": rows},
        }
        return langfuse.api.metrics.metrics(query=json.dumps(query)).data

    people = ask(["userId"])
    total = sum(micros(row["sum_totalCost"]) for row in ask([]))
    models = ask(["providedModelName"], (("totalCost", "sum"), ("totalTokens", "sum"), ("count", "count")))
    # [/guide:costs]
    no_price = {row["providedModelName"] or "(no model name)": int(row["count_count"]) for row in models if float(row["sum_totalTokens"] or 0) > 0 and not float(row["sum_totalCost"] or 0)}
    if exact or len(people) >= most_rows:
        by, way = _add_up_calls(langfuse, start, end, environment), "single calls"
        total = sum(by.values()) if exact else total
    else:
        by, way = {row["userId"]: micros(row["sum_totalCost"]) for row in people}, "metrics"
    nobody = by.pop(None, 0) + by.pop("", 0)
    return Costs(by, nobody, total, no_price, way)


def _add_up_calls(langfuse, start, end, environment) -> dict:
    """Reads every call, page by page, each one once."""
    by, seen = defaultdict(int), set()
    for page in langfuse.iter_observation_pages(fields="core,basic,usage", from_start_time=start, to_start_time=end, environment=environment, limit=1000):
        for row in page.data:
            row = row if isinstance(row, dict) else row.dict()
            if row["id"] in seen:
                continue
            seen.add(row["id"])
            by[row.get("userId") or None] += micros(row.get("totalCost"))
    return dict(by)
