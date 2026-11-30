set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release104"
mkdir -p "$EVIDENCE"
python3 -B tests/test_daniel_conversion_prepare104.py --out "$EVIDENCE/daniel-conversion-prepare"
for test in test_ae_temporal104 test_fsr_ae_fallback104 test_com_init104 test_dxgi_factory_ownership104 test_swapchain_creation_ownership104 test_swapchain_constructor104 test_submission_owner104 test_submission_lock104 test_dispatch_reentry104 test_unsafe_recording104 test_retired_owner104 test_bridge_queue104 test_mochizuki_adapter_selection104 test_xefg_present_admission104 test_xefg_shared_owner104 test_mochizuki_pending_upload104 test_mochizuki_async_owner104 test_mochizuki_pending_runner104; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
