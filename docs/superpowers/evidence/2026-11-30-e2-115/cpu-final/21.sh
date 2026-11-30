set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/perf/depth"
mkdir -p "$EVIDENCE"
python3 -B tests/test_depth_perf24.py --repo . --out "$EVIDENCE/replay" 2>&1 | tee "$EVIDENCE/replay.log"
python3 -B tests/test_nr_live_diagnostics.py 2>&1 | tee "$EVIDENCE/legacy-diagnostics.log"
python3 -B tests/test_depth_crossing_recovery.py 2>&1 | tee "$EVIDENCE/crossing.log"
python3 -B tests/test_depth_freshness_141.py --out "$EVIDENCE/freshness" 2>&1 | tee "$EVIDENCE/freshness.log"
