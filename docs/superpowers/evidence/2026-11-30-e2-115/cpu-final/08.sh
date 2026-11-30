set -euo pipefail
EVIDENCE="$RUNNER_TEMP/stabilization-s10"
mkdir -p "$EVIDENCE"
for test in test_daniel_runtime test_daniel_bootstrap test_daniel_game_flow test_daniel_composition_probe test_daniel_swapchain_interop test_daniel_native_factory_binding test_daniel_binding_retry test_nr_owned_submit236; do
  python3 "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
