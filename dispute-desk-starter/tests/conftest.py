import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from desk.office import Office  # noqa: E402


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in ("STRIPE_SECRET_KEY", "MODEL_URL", "MODEL_NAME", "MODEL_KEY", "DESK_CRASH", "DESK_NOW"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def office(tmp_path):
    shutil.copytree(HERE / "samples", tmp_path / "samples")
    return Office(tmp_path / "data", orders=tmp_path / "samples" / "orders.json")


@pytest.fixture
def jacket(office):
    office.stripe.open_dispute("du_1", "ch_sample_jacket", 18000, "product_not_received")
    office.open("du_1"); return office
