#!/usr/bin/env bash
# Rehearses the shop with each mistake from breaks/catalog.json, and writes who noticed what to results/matrix.json.
# Broken versions must be stopped. The harmless ones must pass.
set -uo pipefail
cd "$(dirname "$0")"; mkdir -p results; export SHOW_RESULT=1; wrong=0; lines=()
node_image="$(grep -m1 -oE 'node:[^ ]+' Dockerfile)"
for pair in none:true $(docker run --rm -v "$PWD/breaks:/b:ro" "$node_image" node -p "JSON.parse(require('fs').readFileSync('/b/catalog.json')).map(b=>b.id+':'+b.ok).join(' ')"); do
  id="${pair%%:*}" ok="${pair##*:}" log="$(mktemp)"
  if [ "$id" = none ]; then ./release.sh > "$log" 2>&1; code=$?; else ./release.sh "$id" > "$log" 2>&1; code=$?; fi
  result="$(grep -m1 '^RESULT ' "$log" | cut -c8-)"; passed=false; grep -q '^All 10 went well' "$log" && passed=true
  if [ "$passed" = "$ok" ]; then echo "as expected   $id: $([ "$passed" = true ] && echo passed || echo stopped)"; else echo "WRONG         $id"; tail -20 "$log"; wrong=1; fi
  lines+=("{\"id\":\"$id\",\"ok\":$ok,\"steps\":${result:-null}}"); rm "$log"
done
# A key that was deleted in a later step is still in the image. The scan has to find it, and an .env file too.
for plant in 'RUN k=aaaaaaaa && echo sk_test_$k$k$k > /key\nRUN rm /key' 'RUN echo TOKEN=1 > /.env' 'ENV SECRET=whsec_aaaaaaaaaaaaaaaaaaaaaaaa'; do
  printf 'FROM %s\n%b\n' "$node_image" "$plant" | docker build --quiet --provenance=false --tag fern-kettle:planted - > /dev/null 2>&1 || { echo "WRONG         could not build the planted image"; wrong=1; continue; }
  if ./scan.sh fern-kettle:planted > /dev/null; then echo "WRONG         the scan missed: $plant"; wrong=1; else echo "as expected   scan stopped: $(printf '%s' "$plant" | cut -c1-34)..."; fi
done
docker image rm fern-kettle:planted > /dev/null 2>&1
(IFS=,; printf '[%s]\n' "${lines[*]}") > results/matrix.json
exit $wrong
