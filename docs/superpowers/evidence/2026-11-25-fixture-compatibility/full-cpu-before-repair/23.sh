set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/perf/fsr-pacing"
mkdir -p "$EVIDENCE"
python3 -B tests/test_fsr_pacing_reset24.py --repo . --out "$EVIDENCE/replay" 2>&1 | tee "$EVIDENCE/replay.log"
