"""Every shop in every storm, against the results that the guide shows."""
import json
from pathlib import Path

import pytest

from storms import SHOPS, STORMS, one

EXPECTED = {(r["shop"], r["storm"]): r for r in json.loads((Path(__file__).parent.parent / "results/storms.json").read_text())}


@pytest.mark.parametrize("storm", STORMS)
@pytest.mark.parametrize("shop", SHOPS)
def test_storm(shop, storm):
    assert one(shop, storm) == EXPECTED[shop, storm]
