set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release21"
mkdir -p "$EVIDENCE"
python3 -B tests/test_nonblocking_present21.py --out "$EVIDENCE/nonblocking-present" 2>&1 | tee "$EVIDENCE/nonblocking-present.log"
python3 -B tests/native_pending_gpu21/test_export_contract21.py --repo . 2>&1 | tee "$EVIDENCE/pending-export-contract.log"
python3 -B tests/native_pending_gpu21/test_oracle.py 2>&1 | tee "$EVIDENCE/pending-oracle.log"
