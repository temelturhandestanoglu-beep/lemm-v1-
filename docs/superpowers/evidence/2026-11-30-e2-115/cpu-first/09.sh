set -euo pipefail
EVIDENCE="$RUNNER_TEMP/stabilization-s11"
mkdir -p "$EVIDENCE"
for test in test_daniel_dispatch_options test_daniel_inner_nonblocking test_daniel_pending_retirement test_daniel_menu_lease test_daniel_capi_retirement test_daniel_nr_live_menu; do
  python3 "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
