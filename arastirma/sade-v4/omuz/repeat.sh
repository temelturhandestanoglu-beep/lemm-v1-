#!/usr/bin/env bash
# Rebuild CPU metrics in an extracted copy. Do not change the Vulkan captures.
set -euo pipefail
cd -- "$(dirname -- "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
data=${1:-data}
tex=${2:-textures}
python3 still.py "$data"
python3 rails.py --candidate candidates.py --out evidence/rails.json
python3 ../bagimsiz/directional.py --candidate candidates.py
python3 boundary.py
python3 transitions.py --candidate candidates.py --out evidence/transitions.json
python3 spectrum.py
python3 exposure.py --candidate candidates.py --out evidence/exposure.json
python3 phase.py
python3 filament.py --smoke --candidate leak.py --out evidence/leak.json
python3 filament.py --candidate candidates.py --out evidence/filament.json
python3 transverse.py --candidate candidates.py --out evidence/transverse.json
python3 filament.py --candidate taps.py --out evidence/taps_wire.json
python3 transverse.py --candidate taps.py --out evidence/taps_transverse.json
python3 tap_still.py "$data"
python3 exposure.py --candidate taps.py --out evidence/taps_exposure.json
python3 transitions.py --candidate taps.py --out evidence/taps_transitions.json
python3 extremes.py
python3 extra.py
python3 stream.py
python3 streams.py
python3 colour_stress.py --candidate candidates.py
python3 noise.py
python3 realtex.py "$tex"
python3 records.py
python3 results.py
python3 moves.py
python3 verify.py
python3 checks.py
