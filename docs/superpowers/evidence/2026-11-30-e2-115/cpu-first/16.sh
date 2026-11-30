set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/fg"
mkdir -p "$EVIDENCE"
python3 -B tests/test_fg_guide_identity_22.py 2>&1 | tee "$EVIDENCE/guide-identity.log"
for test in test_xefg_present_safety22 test_overlay_nonblocking_22 test_anr_guide_hold test_native_guide_lease2382 test_native_guide_diagnostics2382 test_native_guide_metrics2382; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
python3 -B tests/test_anr_guide_hold.py --format-review --out "$EVIDENCE/guide-format" 2>&1 | tee "$EVIDENCE/guide-format.log"
python3 -B tests/test_anr_bridge_markers.py 2>&1 | tee "$EVIDENCE/anr-bridge-markers.log"
