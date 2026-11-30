set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release23/runtime"
mkdir -p "$EVIDENCE"
for test in test_f5_cost25 test_scene_continuity25 test_nr_oom_recovery25 test_renodx_allocation23; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
