#!/usr/bin/env bash
set -euo pipefail
dir=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python3 -B "$dir/${GEN:-make}.py" "$tmp"
for v in "$@"; do
 for type in clean fault; do
    python3 -B "$dir/../koruma/shadercheck.py" --repo . --candidate "$tmp/${v}_$type.comp" --out "$dir/static/${v}_$type" > "$tmp/compile"
    echo "$v $type";grep 'candidate sade ' "$tmp/compile"
 done
done
