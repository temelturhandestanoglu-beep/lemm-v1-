#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
data=${1:-data}
tex=${2:-textures}
python3 -B red.py
python3 -B flicker_cpu.py --self-check
python3 -B proxy.py "$data"
python3 -B colour.py "$data"
python3 -B shortlist.py "$data"
python3 -B flicker_cpu.py --candidate proxy.py --batch batch --out evidence/flicker.json
python3 -B ablation.py
python3 -B realtex.py "$tex"
python3 -B proxy.py long
python3 -B score.py
python3 -B summary.py
python3 -B verify.py
