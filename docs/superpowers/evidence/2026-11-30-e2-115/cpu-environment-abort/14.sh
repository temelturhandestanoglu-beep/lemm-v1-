set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22"
mkdir -p "$EVIDENCE"
python3 -B tests/test_xess_supplied22.py --out "$EVIDENCE/xess" 2>&1 | tee "$EVIDENCE/xess.log"
python3 -B tests/test_custom_fg_display_count.py --out "$EVIDENCE/display-routing" 2>&1 | tee "$EVIDENCE/display-routing.log"
python3 -B tests/stage_routing_140.py 2>&1 | tee "$EVIDENCE/stage-routing.log"
