set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22"
mkdir -p "$EVIDENCE"
python3 -B tests/test_runtime_status22.py 2>&1 | tee "$EVIDENCE/status.log"
