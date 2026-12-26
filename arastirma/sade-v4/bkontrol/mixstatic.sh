#!/usr/bin/env bash
# From the root of the repository.
set -euo pipefail
dir=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python3 -B "$dir/mixmake.py" "$tmp"
for v in {anchor,ac,hybrid}_{clean,fault}; do
 python3 -B "$dir/../koruma/shadercheck.py" --repo . --candidate "$tmp/$v.comp" --out "$dir/static/$v" > "$tmp/compile"
 echo "$v";grep 'candidate sade ' "$tmp/compile"
done
