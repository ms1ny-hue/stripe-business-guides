"""Runs only against the compose file with passwords:

    docker compose -f compose.secure.yml up -d
    SECURE_URL=https://127.0.0.1:9201 SECURE_PASSWORD=... pytest tests/test_security.py
"""
import os
import secrets
import time

import pytest
from opensearchpy import AuthorizationException, OpenSearch

import security
from declines.rows import from_charge, to_charge
from declines.sample import make_payments
from declines.store import create, save

URL, PASSWORD = os.environ.get("SECURE_URL"), os.environ.get("SECURE_PASSWORD")
pytestmark = pytest.mark.skipif(not (URL and PASSWORD), reason="needs SECURE_URL and SECURE_PASSWORD")


def user(name: str, password: str) -> OpenSearch:
    # The demo certificates are self-made, so this test does not check them. Your own code must: set OPENSEARCH_CA.
    return OpenSearch(URL, http_auth=(name, password), verify_certs=False, ssl_show_warn=False)


@pytest.fixture(scope="module")
def access():
    admin = user("admin", PASSWORD)
    admin.indices.delete(index="payments-secure", ignore_unavailable=True)
    create(admin, "payments-secure", alias=None)
    security.apply(admin)
    out = {}
    for role in security.ROLES:
        secret = secrets.token_urlsafe(24)
        admin.transport.perform_request("PUT", f"/_plugins/_security/api/internalusers/test-{role}", body={"password": secret, "opendistro_security_roles": [role]})
        out[role] = user(f"test-{role}", secret)
    time.sleep(1)
    yield admin, out
    for role in security.ROLES:
        admin.transport.perform_request("DELETE", f"/_plugins/_security/api/internalusers/test-{role}")


def test_who_can_do_what(access):
    admin, who = access
    records = [from_charge(to_charge(r)) for r in make_payments() if "okafor" in r["email"]]
    assert save(who["payments_writer"], records, "payments-secure")["new"] == 4
    admin.indices.refresh(index="payments-secure")
    with pytest.raises(AuthorizationException):
        who["payments_writer"].search(index="payments-secure")
    find = {"query": {"multi_match": {"query": "okafor", "fields": ["name", "email.words"]}}}
    assert who["payments_support"].search(index="payments-secure", body=find)["hits"]["total"]["value"] == 4
    with pytest.raises(AuthorizationException):
        who["payments_support"].delete_by_query(index="payments-secure", body={"query": {"match_all": {}}})
    seen = who["payments_analyst"].search(index="payments-secure")["hits"]["hits"]
    assert len(seen) == 4
    for hit in seen:
        assert "okafor" not in str(hit["_source"]).lower()
        assert hit["_source"]["reason"] in ("", "incorrect_cvc")
