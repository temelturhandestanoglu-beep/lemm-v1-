#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
case "$1" in
 realtex) python3 realtex.py "${2:-textures}";;
 stream|streams|noise) python3 "$1.py";;
 colour) python3 ../omuz/colour_stress.py --candidate axis.py --out evidence/colour_stress.json;;
 *) exit 2;;
esac
