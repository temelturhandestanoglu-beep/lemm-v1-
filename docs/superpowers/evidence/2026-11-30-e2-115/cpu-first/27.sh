set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release23/upstream"
mkdir -p "$EVIDENCE"
python3 -B tests/test_agility_runtime23.py --out "$EVIDENCE/agility" 2>&1 | tee "$EVIDENCE/agility.log"
python3 -B tests/test_upstream_stability23.py --group all --out "$EVIDENCE/stability" 2>&1 | tee "$EVIDENCE/stability.log"
python3 -B tests/test_fg_source_timing159.py 2>&1 | tee "$EVIDENCE/source-timing.log"
python3 -B tests/xefg_cut_ownership_140.py 2>&1 | tee "$EVIDENCE/cut-ownership.log"
python3 -B tests/test_present_submission_boundary.py --out "$EVIDENCE/present-submission" 2>&1 | tee "$EVIDENCE/present-submission.log"
