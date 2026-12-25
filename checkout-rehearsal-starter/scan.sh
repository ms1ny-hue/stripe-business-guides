#!/usr/bin/env bash
# Looks for keys inside an image: in every layer, in its settings and in its build history. Prints where, never the key.
#   ./scan.sh IMAGE
set -euo pipefail
pattern='(sk|rk)_(live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9+/]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY'
box="$(mktemp -d)"; trap 'rm -rf "${box:?}"' EXIT
docker save "$1" | tar -xf - -C "$box"
found=0 layers=0
if docker history --no-trunc --format '{{.CreatedBy}}' "$1" | grep -Eq "$pattern"; then echo "A key is in the build history."; found=1; fi
if docker image inspect --format '{{json .Config}}' "$1" | grep -Eq "$pattern"; then echo "A key is in the settings of the image."; found=1; fi
while IFS= read -r file; do
  if tar -tf "$file" > /dev/null 2>&1; then
    layers=$((layers + 1))
    # .env files and key files should not be in there at all
    if names="$(tar -tf "$file" | grep -E '(^|/)\.env$')"; then echo "An .env file is inside: $names"; found=1; fi
    # node_modules holds the examples from the documentation of packages. Look at your own files only.
    if tar -xOf "$file" --exclude='*/node_modules/*' 2> /dev/null | grep -aEq "$pattern"; then echo "A key is in a layer of the image."; found=1; fi
  fi
done < <(find "$box" -type f -size +0)
[ "$layers" -gt 0 ] || { echo "Could not read the image."; exit 1; }
[ "$found" = 0 ] || { echo "Take it out of the image, then change the key: it counts as seen."; exit 1; }
echo "No keys found in $layers layers."
