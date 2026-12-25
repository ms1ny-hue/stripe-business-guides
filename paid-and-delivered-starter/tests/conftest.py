import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from shop import book, worker  # noqa: E402
from shop.config import Config, stripe_client  # noqa: E402
from storms import Town  # noqa: E402


@pytest.fixture(scope="module")
def _town():
    with Town("good", PAGE_MAX="3") as t:
        t.kill("worker")  # these tests do the worker's job by hand
        yield t


@pytest.fixture
def town(_town):
    t = _town
    t.post("goods", "/_mood", fail=0, slow_before=0, slow_after=0)
    t.post("stripe", "/_give_up")  # forget the messages of the test before
    db = book.open_book(t.env["SHOP_DB"])
    db.execute("delete from orders")
    config = Config("sk_test_practice", "whsec_practice", t.url["stripe"], t.url["goods"], t.env["SHOP_DB"], 60, 0, 3)
    client, before = stripe_client(config), t.places()
    with httpx.Client(timeout=20, trust_env=False) as http:
        def work():
            return worker.work_once(db, client, http, config)
        yield SimpleNamespace(t=t, db=db, client=client, http=http, config=config, work=work, state=lambda sid: book.state_of(db, sid), new_places=lambda: t.places() - before)
