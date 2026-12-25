"""Runs each shop as a real program, breaks things on purpose, and counts what the customer got.

    python storms.py            all shops, all storms
    python storms.py good       only the good shop
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

HERE = Path(__file__).parent
SHOPS = {
    "page": ("The thank-you page delivers", "weak_shops.thank_you_page:app"),
    "message": ("Stripe's message delivers", "weak_shops.deliver_in_message:app"),
    "memory": ("Say thanks, deliver from memory", "weak_shops.deliver_after_answer:app"),
    "good": ("Write it down first", "shop.app:app"),
}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Town:
    """One shop, one stand-in for Stripe, one delivery side. Every storm gets a new town."""

    cwd = HERE  # where the shop's code is

    def __init__(self, shop: str, **extra: str):
        self.shop, self.folder = shop, tempfile.TemporaryDirectory(prefix="paid-")
        self.ports = {n: free_port() for n in ("shop", "stripe", "goods")}
        url = {n: f"http://127.0.0.1:{p}" for n, p in self.ports.items()}
        self.url = url
        self.env = {**os.environ, "STRIPE_KEY": "sk_test_practice", "STRIPE_WEBHOOK_SECRET": "whsec_practice", "STRIPE_API_BASE": url["stripe"], "DELIVERY_URL": url["goods"],
                    "SHOP_URL": url["shop"], "SHOP_DB": f"{self.folder.name}/shop.db", "FIRST_WAIT": "0.15", "LEASE_SECONDS": "1.5", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", **extra}
        self.running: dict[str, subprocess.Popen] = {}
        self.http = httpx.Client(timeout=20, trust_env=False)

    def __enter__(self):
        self.serve("stripe", "standins.stripe_standin:app")
        self.serve("goods", "standins.class_platform:app")
        self.open_shop()
        for name in ("stripe", "goods"):
            self.wait_for(name)
        return self

    def __exit__(self, *_):
        for name in list(self.running):
            self.kill(name)
        self.http.close()
        self.folder.cleanup()

    def serve(self, name: str, app: str):
        self.running[name] = subprocess.Popen([sys.executable, "-m", "uvicorn", app, "--port", str(self.ports[name]), "--log-level", "critical"], cwd=self.cwd, env=self.env)

    def wait_for(self, name: str):
        for _ in range(300):
            try:
                self.http.get(self.url[name] + "/")
                return
            except httpx.TransportError:
                time.sleep(0.05)
        raise RuntimeError(f"{name} did not start")

    def open_shop(self):
        self.serve("shop", SHOPS[self.shop][1])
        if self.shop == "good":
            self.running["worker"] = subprocess.Popen([sys.executable, "-m", "shop.worker"], cwd=self.cwd, env=self.env, stderr=subprocess.DEVNULL)
        self.wait_for("shop")

    def kill(self, name: str):
        p = self.running.pop(name, None)
        if p:
            p.send_signal(signal.SIGKILL)  # no goodbye: like a power cut for this program
            p.wait()

    def shop_falls_over(self):
        self.kill("shop")
        self.kill("worker")

    def post(self, name: str, path: str, **body):
        return self.http.post(self.url[name] + path, json=body)

    def pay(self, **want) -> str:
        return self.post("stripe", "/_pay", **want).json()["id"]

    def customer_sees_thanks(self, sid: str):
        try:
            return self.http.get(self.url["shop"] + "/thanks", params={"session_id": sid, "email": "dana@example.com", "item": "bread class"}).status_code
        except httpx.HTTPError:
            return 0

    def stripe_sends(self, again=False) -> list[int]:
        return self.post("stripe", "/_deliver", again=again).json()["answers"]

    def places(self) -> int:
        return len(self.http.get(self.url["goods"] + "/_places").json()["places"])

    def calm_down(self, want: int, longest: float = 6):
        """Gives the shop time to finish, then a little longer, to catch a second delivery."""
        end = time.time() + (longest if self.shop == "good" else 0.6)
        while self.places() < want and time.time() < end:
            time.sleep(0.05)
        time.sleep(0.5)

    def nightly(self):
        if self.shop == "good":
            subprocess.run([sys.executable, "-m", "shop.nightly"], cwd=self.cwd, env=self.env, check=True, capture_output=True)


# Each storm says how many places the customer is owed, and makes trouble. The shop with the thank-you page gets its visit there.
def calm(t: Town):
    sid = t.pay()
    t.stripe_sends()
    t.customer_sees_thanks(sid)
    return 1


def closed_tab(t: Town):
    t.pay()
    t.stripe_sends()
    return 1


def twice(t: Town):
    sid = t.pay()
    t.stripe_sends()
    t.customer_sees_thanks(sid)
    t.stripe_sends(again=True)
    t.customer_sees_thanks(sid)
    return 1


def goods_down(t: Town):
    t.post("goods", "/_mood", fail=1)
    sid = t.pay()
    t.stripe_sends()
    t.customer_sees_thanks(sid)
    t.stripe_sends()  # Stripe tries again only if the first answer was not a yes
    return 1


def falls_over(t: Town, mood: str = "slow_before"):
    t.post("goods", "/_mood", **{mood: 1.2})
    sid = t.pay()
    first = threading.Thread(target=t.customer_sees_thanks if t.shop == "page" else t.stripe_sends, args=(sid,) if t.shop == "page" else ())
    first.start()
    for _ in range(100):  # wait until the order has reached the delivery side, then pull the plug
        if t.http.get(t.url["goods"] + "/_places").json()["seen"]:
            break
        time.sleep(0.02)
    time.sleep(0.15)
    t.shop_falls_over()
    first.join()
    time.sleep(1.2)
    t.open_shop()
    t.stripe_sends()
    return 1


def falls_over_late(t: Town):
    return falls_over(t, "slow_after")


def message_lost(t: Town):
    t.shop_falls_over()
    t.pay()
    t.stripe_sends()
    t.post("stripe", "/_give_up")  # three days have passed
    t.open_shop()
    t.nightly()
    return 1


def forged(t: Town):
    fake = {"id": "evt_fake", "object": "event", "type": "checkout.session.completed", "data": {"object": {"id": "cs_test_fake", "object": "checkout.session", "customer_details": {"email": "thief@example.com"}, "metadata": {"item": "bread class"}, "payment_status": "paid"}}}
    t.post("shop", "/webhook", **fake)
    t.customer_sees_thanks("cs_test_fake")
    return 0


def bank_says_no(t: Town):
    sid = t.pay(how="bank")
    t.stripe_sends()
    t.customer_sees_thanks(sid)
    time.sleep(0.4)
    t.post("stripe", "/_bank", id=sid, ok=False)
    t.stripe_sends()
    return 0


STORMS = {"calm": calm, "closed_tab": closed_tab, "twice": twice, "goods_down": goods_down, "falls_over": falls_over, "falls_over_late": falls_over_late, "message_lost": message_lost, "forged": forged, "bank_says_no": bank_says_no}


def verdict(owed: int, got: int) -> str:
    return "ok" if got == owed else "given_away" if owed == 0 else "lost" if got == 0 else "twice"


def one(shop: str, storm: str, town=Town) -> dict:
    with town(shop) as t:
        owed = STORMS[storm](t)
        t.calm_down(owed)
        got = t.places()
    return {"shop": shop, "storm": storm, "owed": owed, "got": got, "verdict": verdict(owed, got)}


def main():
    shops = [s for s in SHOPS if s in sys.argv[1:]] or list(SHOPS)
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda job: one(*job), [(s, w) for s in shops for w in STORMS]))
    for shop in shops:
        print(f"\n{SHOPS[shop][0]}")
        for r in (r for r in rows if r["shop"] == shop):
            print(f"  {r['storm']:<16} owed {r['owed']}, got {r['got']}   {r['verdict']}")
    if len(shops) == len(SHOPS):
        (HERE / "results/storms.json").write_text(json.dumps(rows, indent=1) + "\n")
    return rows


if __name__ == "__main__":
    main()
