"""Watches every connection that this Python program opens, and stops the ones that leave this computer."""
import ipaddress
import socket
import sys

seen: list[str] = []
_allowed: set[str] | None = None


# [guide:watch]
def _hook(event, args):
    if _allowed is None or event not in ("socket.getaddrinfo", "socket.connect", "socket.sendto"):
        return
    where = args[0] if event == "socket.getaddrinfo" else args[-1]
    host = where[0] if isinstance(where, tuple) else where
    if not isinstance(host, str):
        return  # a file on this computer, not the network
    seen.append(host)
    if host in ("localhost", *_allowed):
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    raise ConnectionRefusedError(f"Stopped: this program tried to reach {host}")
# [/guide:watch]


def start(allow=()):
    """`allow`: names that may be reached too, such as api.stripe.com. Their addresses are looked up now and allowed as well."""
    global _allowed
    if _allowed is None:
        sys.addaudithook(_hook)
    names = set(allow)
    _allowed = None
    for name in allow:
        try:
            names |= {info[4][0] for info in socket.getaddrinfo(name, 443)}
        except OSError:
            pass
    _allowed = names
    seen.clear()
