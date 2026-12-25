# Notes for AI coding tools

- Run `npm test` and `npm run types` after each change.
- Keep these rules: whole cents; a share goes out only when the order is paid, delivered and not disputed; the book claims a share before the call; no answer from Stripe means ask, not send again; `charge.refunded` is the only trigger for taking a share back; the signature is checked on the raw bytes.
- `src/money.mjs` is shared with a web page. Keep it free of Node-only code.
- `src/standin.mjs` must stay as strict as Stripe's docs. Do not make it kinder to pass a test.
- Never add a live key, a real customer or a real seller.
- `[guide:...]` comment lines mark excerpts for the web guide. Leave them.
