"""The guide's 40 customers, offline: no key, no account, no network. Run: python demo.py"""
from margin.customers import CUSTOMERS, FEE_CENTS, PLAN_CENTS, chat_tokens
from margin.langfuse_costs import Costs
from margin.prices import cost_micros
from margin.report import compare, problems, text
from margin.stripe_money import Money

costs = {c["id"]: c["chats"] * cost_micros("demo-large", chat_tokens(c)) for c in CUSTOMERS}
found = Costs(costs, total=sum(costs.values()))
money = Money({c["id"]: PLAN_CENTS - FEE_CENTS for c in CUSTOMERS})
print("Made-up customers, example AI prices.\n")
print(text(compare(found, money), found, money))
print("\nProblems with the data:", problems(found, money) or "none")
