set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release20"
mkdir -p "$EVIDENCE"
python3 tests/test_mochizuki_storage_roots20.py --out "$EVIDENCE/mochi-storage-roots" 2>&1 | tee "$EVIDENCE/mochi-storage-roots.log"
python3 tests/test_mochizuki_storage_loader20.py --out "$EVIDENCE/mochi-storage-loader" 2>&1 | tee "$EVIDENCE/mochi-storage-loader.log"
