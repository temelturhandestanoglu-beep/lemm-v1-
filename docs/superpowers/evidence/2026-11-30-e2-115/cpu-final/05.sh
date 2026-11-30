set -euo pipefail
EVIDENCE="$RUNNER_TEMP/stabilization-s1"
mkdir -p "$EVIDENCE"
for test in test_daniel_wrapped_present test_daniel_present_failure test_daniel_options_cache_s7 test_anr_live_options2381 test_daniel_cache_boundaries_s7 test_owned_mutex_threads_s1 test_wrapper_nonblocking_s1 test_swapchain_reentry_s5 test_streamline_status_s6 test_xefg_shutdown_s8 test_xefg_lifecycle_failures test_xefg_menu_retirement test_xefg_recovery_1472 test_xefg_recovery_liveness test_bridge_final_release_157 test_host_fg_switch test_dynamic_mfg test_mochi_presented_telemetry; do
  python3 "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
