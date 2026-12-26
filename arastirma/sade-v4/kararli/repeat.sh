#!/usr/bin/env bash
# Rebuild in a disposable copy. The original markers stay read-only.
set -euo pipefail
cd -- "$(dirname -- "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
data=${1:-data}
tex=${2:-textures}
python3 red.py
python3 balance_ablation.py
python3 ../denge/flicker_cpu.py --lab ../isik --candidate candidates.py --batch with_control --out evidence/flicker.json
python3 colour_stress.py --candidate candidates.py
python3 noise.py
python3 stream.py
python3 realtex.py "$tex"
python3 images.py "$data"
python3 sensitivity.py "$data"
python3 clampstudy.py "$data"
python3 predict.py --controls ../denge/evidence --out evidence/prediction.json
python3 records.py
python3 results.py
python3 compare.py
python3 verify.py
