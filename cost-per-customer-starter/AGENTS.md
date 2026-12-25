# For AI coding tools working in this folder

- Run `pytest` before and after a change. Everything must pass offline, with no key.
- Money is whole numbers: cents for payments, millionths of a dollar for AI cost. Never add up floats.
- No AI call without a Stripe customer ID (`cus_...`), and no model without a price in `margin/prices.py`.
- Never send the words of a customer, a name or an email address to Langfuse.
- The limit check and the Stripe meter use our own records (`margin/guard.py`), never Langfuse.
- `data/cases.json` holds the rules that the web page shares. Change both sides together.
- Only sandbox keys. Do not remove the check in `sandbox_client`.
- Do not make payments, change prices or write to customers. Prepare, and let a person decide.
