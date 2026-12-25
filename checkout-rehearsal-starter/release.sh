#!/usr/bin/env bash
# Builds the shop once, rehearses that exact build, and marks it for release only if all ten sales went well.
#   ./release.sh            the real thing
#   ./release.sh cents      with one mistake from breaks/catalog.json, to see it stopped
set -euo pipefail
cd "$(dirname "$0")"
break="${1:-none}" room="rehearsal-$$"
# [guide:release]
# 1. Build once. The ID is a fingerprint of the result.
id_file="$(mktemp)"
docker build --quiet --provenance=false --iidfile "$id_file" \
  --build-arg BREAK="$break" ${DOCKER_BUILD_EXTRA:-} . > /dev/null
id="$(cat "$id_file")"; rm "$id_file"
echo "Built $id"

# 2. Look for keys and passwords inside. 3. Rehearse this ID, not a name that could move.
./scan.sh "$id"
export SHOP_IMAGE="$id"
trap 'docker compose -p "$room" down --volumes --timeout 2 > /dev/null 2>&1' EXIT
if ! docker compose -p "$room" up --detach --wait --quiet-pull shop > /dev/null 2>&1; then
  docker compose -p "$room" logs shop
  echo "The shop did not start. Nothing was released."; exit 1
fi
if ! docker compose --progress quiet -p "$room" run --rm -T -e SHOW_RESULT rehearsal; then
  echo "Nothing was released. Customers still have the version from before."; exit 1
fi

# 4. Only now does this ID get the name that goes live. The one before keeps a name too, for the way back.
if [ "$break" != none ]; then echo "It passed. A practice version never goes live."; exit 1; fi
old="$(docker image inspect --format '{{.Id}}' fern-kettle:live 2> /dev/null || true)"
if [ -n "$old" ] && [ "$old" != "$id" ]; then docker tag "$old" fern-kettle:before; fi
docker tag "$id" fern-kettle:live
echo "$(date -u +%FT%TZ) $id" >> releases.log
echo "Released: fern-kettle:live is now $id"
# [/guide:release]
