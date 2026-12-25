"""Sends the guide's 40 made-up customers to a Langfuse of your own, one record per chat, dated now.

    python setup_langfuse.py && python load_demo.py
"""
from langfuse import Langfuse, propagate_attributes

from margin.customers import CUSTOMERS, chat_tokens


def load(langfuse) -> int:
    sent = 0
    for c in CUSTOMERS:
        with propagate_attributes(user_id=c["id"]):
            for _ in range(c["chats"]):
                with langfuse.start_as_current_observation(name="chat", as_type="generation", model="demo-large") as seen:
                    seen.update(usage_details=chat_tokens(c))
                sent += 1
        langfuse.flush()
    return sent


if __name__ == "__main__":
    print("Chats sent:", load(Langfuse(environment="demo")))
