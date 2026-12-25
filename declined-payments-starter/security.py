"""Creates three kinds of access on an OpenSearch that has its security part switched on.

    writer   saves payments, and cannot read them
    support  finds one payment for a customer on the phone
    analyst  counts and groups, and sees scrambled names, emails and card endings
"""
from declines.store import connect

# [guide:roles]
def role(actions: list[str], **more) -> dict:
    return {"index_permissions": [{"index_patterns": ["payments-*"], "allowed_actions": actions, **more}]}


ROLES = {
    "payments_writer": role(["indices:data/write/index", "indices:data/write/bulk*"])
    | {"cluster_permissions": ["indices:data/write/bulk"]},
    "payments_support": role(["read"]),
    "payments_analyst": role(["read"], masked_fields=["name", "email", "last4", "card"]),
}
# [/guide:roles]


def apply(client) -> None:
    for name, rights in ROLES.items():
        client.transport.perform_request("PUT", f"/_plugins/_security/api/roles/{name}", body=rights)


if __name__ == "__main__":
    apply(connect())
    print("Created:", ", ".join(ROLES), "\nNow give each person or program its own user, with one of these roles.")
