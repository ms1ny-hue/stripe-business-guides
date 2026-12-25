# Checkout rehearsal starter

A small made-up shop, and a script that lets an update go live only after ten pretend sales went well. It runs on your own computer with Docker. No account, no key, no money.

Made for the guide [Will your next update break checkout?](https://agenticfinancehq.com/resources/will-an-update-break-checkout) by Michael Stanat. Independent. Neither Stripe nor Docker wrote or approved it.

## Try it

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose, and a terminal with Bash. On Windows, use WSL.

```
./release.sh            # build, look for keys, ten sales, mark as live
./release.sh cents      # the same shop, charging $0.64. It gets stopped
./prove.sh              # every practice version. Takes a few minutes
./back.sh               # makes the version from before live again
```

The practice versions are in `breaks/catalog.json`: eight broken ones and two harmless ones. `prove.sh` writes who noticed what to `results/matrix.json`.

Walk through the shop yourself (cards: 4242 4242 4242 4242 works, 4000 0000 0000 9995 is declined):

```
SHOP_IMAGE=fern-kettle:live docker compose -f compose.yml -f compose.open.yml up shop
```

Then open http://localhost:3000. Stop it with Ctrl+C and `docker compose -f compose.yml -f compose.open.yml down`.

The parts that need no Docker: `npm ci && npm test` (Node 22 or newer).

## What is in here

| Folder | What it does |
| --- | --- |
| `src/` | The shop: one product, one button, Stripe Checkout, a refund for the team |
| `Dockerfile` | Packs the shop into one image |
| `stand-in/` | A small program that plays Stripe |
| `rehearsal/` | The ten pretend sales |
| `compose.yml` | The closed room they all run in, with no way to the internet |
| `release.sh`, `back.sh`, `scan.sh` | Go live, go back, look for keys |
| `prompts/` | Seven prompts for an AI coding tool, for your own shop |

## Use it for your own shop

1. Replace `src/` with your shop. Take `breaks/` out of the Dockerfile.
2. Teach the stand-in the requests that your code sends. It knows five.
3. Change the ten sales so that they press your buttons.
4. Put the shape of your live tables into `db/live-shape.sql`, without data.
5. In a company network with its own certificates, `DOCKER_BUILD_EXTRA` passes more options to `docker build`.

## Limits

Reference code for practice, not a finished product. The shop starts only with a Stripe test key. The stand-in is not Stripe: also run a sale, a decline and a refund in a Stripe sandbox. The sales read the page as text, so a button that needs JavaScript also needs a browser robot. `scan.sh` looks for common key formats in your own files, not inside `node_modules`. The database keeps nothing after a run.

MIT license.
