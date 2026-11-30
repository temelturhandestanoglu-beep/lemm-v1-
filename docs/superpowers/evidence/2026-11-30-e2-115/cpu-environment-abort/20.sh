set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/round3/xell"
mkdir -p "$EVIDENCE"
python3 -B tests/test_xell_retirement23.py --source . --out "$EVIDENCE/replay" 2>&1 | tee "$EVIDENCE/replay.log"
