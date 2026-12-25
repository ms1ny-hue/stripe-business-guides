# For AI coding tools

- Sandbox only. Never add support for live Stripe keys or live events here.
- `pytest` must pass, with OpenSearch running (`docker compose up -d --wait`). `python demo.py` must run with no key.
- Never store a full card number, a security code, an address, a phone number or an IP address. The index is `dynamic: strict` on purpose.
- One record per attempt. Its id is the charge id. Never let an older message replace a newer record.
- The four groups in `codes.json` are our reading of Stripe's page. Stripe's own `advice_code` wins when there is one.
- Never tell a customer that a card is lost, stolen or suspected of fraud.
- `declines/sample.py` has to give the same rows as the website. If you change it, the hash test fails. That is the point.
- `docker-compose.yml` has no password. Never point it at anything but 127.0.0.1, and never load real payments into it.
- Never weaken a test to make a change pass. All data here is made up.
