set -euo pipefail
EVIDENCE="$RUNNER_TEMP/fps-priority"
mkdir -p "$EVIDENCE"
for test in test_nr_motion_validity test_xefg_batch_status test_producer_frame_roles2382 test_dlssg_frame_role_hook test_dlssg_present_marker_boundary test_antilag2_marker_history; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
python3 -B tests/test_xefg_batch_status.py --probe-producer-roles --out "$EVIDENCE/xefg-producer-consumer" 2>&1 | tee "$EVIDENCE/xefg-producer-consumer.log"
