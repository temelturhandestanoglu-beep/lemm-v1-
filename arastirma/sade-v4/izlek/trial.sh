#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
case "$1" in
 tiles) python3 tiles.py "${2:-data}";;
 rails) python3 ../omuz/rails.py --candidate rail_control.py --out evidence/rails.json;;
 filament|transverse|transitions|exposure) python3 "../omuz/$1.py" --candidate axis.py --out "evidence/$1.json";;
 oblique) python3 ../eksen/oblique.py --candidate axis.py --out evidence/oblique.json;;
 *) exit 2;;
esac
