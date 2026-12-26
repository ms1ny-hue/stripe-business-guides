# Notes for AI coding tools

- Run `npm test` and `npm run types` after each change.
- Keep these rules: ask Stripe for the current state, never trust the content of a message; one look at a time for each sale; the email typed at checkout opens nothing by itself; a new pass for each visit; the free part ends inside the signed pass; the signature is checked on the raw bytes.
- `src/rules.mjs` is shared with a web page. Keep it free of Node-only code.
- `src/standin.mjs` must stay as strict as the real documents. Do not make it kinder to pass a test.
- Never add a live key, a real buyer or a private signing key.
- `[guide:...]` comment lines mark excerpts for the web guide. Leave them.
