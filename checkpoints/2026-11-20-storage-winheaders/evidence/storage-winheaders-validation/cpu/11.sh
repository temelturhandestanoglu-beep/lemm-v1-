set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release20"
mkdir -p "$EVIDENCE"
python3 tests/test_upstream_20.py --out "$EVIDENCE/test_upstream_20" 2>&1 | tee "$EVIDENCE/test_upstream_20.log"
python3 tests/test_mochizuki_upstream20.py --group pal --out "$EVIDENCE/mochi-pal" 2>&1 | tee "$EVIDENCE/mochi-pal.log"
python3 tests/test_mochizuki_upstream20.py --group aco --out "$EVIDENCE/mochi-aco" 2>&1 | tee "$EVIDENCE/mochi-aco.log"
python3 tests/test_mochizuki_model_alias20.py --out "$EVIDENCE/mochi-models" 2>&1 | tee "$EVIDENCE/mochi-models.log"
python3 tests/test_nr_model_producer_identity.py --out "$EVIDENCE/mochi-model-identity" 2>&1 | tee "$EVIDENCE/mochi-model-identity.log"
python3 tests/test_nr_build_contract164.py 2>&1 | tee "$EVIDENCE/mochi-build-contract.log"
