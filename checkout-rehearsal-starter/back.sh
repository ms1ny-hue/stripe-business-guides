#!/usr/bin/env bash
# The way back: makes the version from before live again. No build, no waiting.
set -euo pipefail
cd "$(dirname "$0")"
docker image inspect fern-kettle:before > /dev/null 2>&1 || { echo "There is no version from before yet."; exit 1; }
docker tag fern-kettle:before fern-kettle:live
id="$(docker image inspect --format '{{.Id}}' fern-kettle:live)"
echo "$(date -u +%FT%TZ) $id back" >> releases.log; echo "Back to $id"
