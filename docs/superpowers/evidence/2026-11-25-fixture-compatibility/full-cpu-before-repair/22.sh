set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/perf/daniel"
mkdir -p "$EVIDENCE"
python3 -B tests/test_daniel_idle24.py --repo . --out "$EVIDENCE/replay" 2>&1 | tee "$EVIDENCE/replay.log"
