#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
data=${1:-data}
python3 -B first.py
for f in fit explore more test_more spot focus filter finalgrid reduced detail; do
    python3 -B "$f.py" "$data"
done
python3 -B light.py --candidate reduced.py --names shade,chroma,lean --out light.json
python3 -B check_light.py
for f in phase long advanced report test_records check; do python3 -B "$f.py"; done
