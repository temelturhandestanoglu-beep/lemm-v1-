set -euo pipefail
EVIDENCE="$RUNNER_TEMP/stabilization-s1"
mkdir -p "$EVIDENCE"
for test in swapchain_interfaces_140 swapchain_lifetime_140 test_xefg_blocking_flags159 test_anr_dispatch_token159; do
  python3 "tests/$test.py" 2>&1 | tee "$EVIDENCE/$test.log"
done
