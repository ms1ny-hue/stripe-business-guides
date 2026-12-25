import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture
def guard(tmp_path):
    from margin.guard import Guard

    return Guard(tmp_path / "t.db", limit=1_000_000)


@pytest.fixture
def quiet():
    """A Langfuse client that sends nothing."""
    from langfuse import Langfuse

    return Langfuse(public_key="pk-lf-quiet", secret_key="sk-lf-quiet", base_url="http://127.0.0.1:9", tracing_enabled=False)


def pytest_collection_modifyitems(items):
    if not os.environ.get("LANGFUSE_BASE_URL"):
        for item in items:
            if "live" in item.keywords:
                item.add_marker(pytest.mark.skip(reason="no Langfuse running"))
