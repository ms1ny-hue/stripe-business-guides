"""Talks to Ollama on this computer, and to nothing else."""
import ipaddress
import json
import os
from urllib.parse import urlsplit

DEFAULT_MODEL = os.environ.get("ASK_MODEL", "qwen3:4b-instruct")


class NotLocal(Exception):
    pass


# [guide:local]
def must_be_local(host: str) -> str:
    """Only this computer, or the `ollama` container beside us on a network without internet."""
    name = urlsplit(host if "//" in host else f"http://{host}").hostname or ""
    if name == "localhost" or (name == "ollama" and os.environ.get("ASK_IN_COMPOSE") == "1"):
        return host
    try:
        if ipaddress.ip_address(name).is_loopback:
            return host
    except ValueError:
        pass
    raise NotLocal(f"{name or host} is not this computer. Nothing was sent.")


def must_be_offline_model(client, model: str) -> None:
    """Ollama can also run models on its own servers. We ask it to prove that this is switched off."""
    if model.endswith("cloud"):
        raise NotLocal(f"{model} runs on Ollama's servers. Nothing was sent.")
    if not client.cloud_disabled():
        raise NotLocal("Ollama's cloud features are on. Set OLLAMA_NO_CLOUD=1, restart Ollama, and try again.")
# [/guide:local]


class Ollama:
    def __init__(self, model=DEFAULT_MODEL, host=None):
        import ollama  # here, so that the practice model works without the package
        host = must_be_local(host or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434")
        # trust_env=False: a proxy setting on this computer must not carry the words elsewhere.
        self.model, self.client = model, ollama.Client(host=host, trust_env=False, follow_redirects=False, timeout=180)
        must_be_offline_model(self, model)

    def cloud_disabled(self) -> bool:
        reply = self.client._client.get("/api/status")
        return reply.status_code == 200 and reply.json().get("cloud", {}).get("disabled") is True

    def ask(self, system: str, user: str, schema: dict) -> dict:
        reply = self.client.chat(model=self.model, messages=[{"role": "system", "content": system}, {"role": "user", "content": user}], format=schema, options={"temperature": 0, "num_ctx": 4096, "num_predict": 200}, **({"think": False} if self.model.startswith(("qwen3:1", "qwen3:0", "qwen3-1")) else {}))
        return json.loads(reply.message.content)


class Practice:
    """A stand-in that follows simple word rules. It lets you try the program before you install Ollama. It is not an AI."""
    model = "practice (word rules, no AI)"
    HINTS = [("charged_twice", ("twice", "double", "two times", "duplicate")), ("refund_status", ("refund", "money back")), ("who_owes", ("owe", "late", "overdue", "unpaid")), ("failed_payments", ("fail", "declin")), ("total_sales", ("sell", "sales", "sold", "take in", "revenue")), ("customer_history", ("history", "so far", "paid", "last payment"))]

    def ask(self, system, user, schema):
        if "question" in schema["properties"]:
            t = user.lower()
            q = next((q for q, words in self.HINTS if any(w in t for w in words)), "none")
            return {"question": q, "period": "last_month" if "last month" in t else "all" if "ever" in t else "this_month"}
        return {"answer": " ".join(line.replace(": ", " is ", 1) + "." for line in user.splitlines() if ": " in line)}
