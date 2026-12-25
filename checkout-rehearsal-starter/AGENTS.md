# For AI coding tools

- `./release.sh` is the only way to mark a version as live. Never run `docker tag ... fern-kettle:live` yourself.
- Never put a key in the code, the Dockerfile, a build argument or an `.env` file inside the image. Test keys only. Live keys stay refused.
- After a change to `src/`, `stand-in/` or `rehearsal/`: run `npm test`, then `./release.sh`, then `./prove.sh`. All must end well.
- A new sale in `rehearsal/steps.mjs` needs a practice break in `breaks/catalog.json` that only a missing check would let through.
- Keep the guard `and state = 'waiting'` in `src/server.mjs`. It makes a message that comes twice deliver once.
- The room in `compose.yml` stays `internal`. Do not give it a way to the internet.
