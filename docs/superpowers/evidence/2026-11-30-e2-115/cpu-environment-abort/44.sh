set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release103"
mkdir -p "$EVIDENCE"
for test in test_frame_lifecycle103 test_frame_lifecycle_dx12_103 test_gpu_uses103 test_native_recording_proof103 test_submission_uses103 test_ifg_copy_consumers103 test_provider_consumers103 test_fsr_owned_slots103 test_fsr_inputs103 test_fsr_conversion103 test_shader_helper_lifetime103 test_hudfix_conversion103 test_shader_helper_callers103 test_helper_pipeline103 test_native_owner103 test_native_owner_entry103 test_sl_native103 test_sl_color103 test_nr_workspace103 test_nr_source_ownership103 test_host_deadline103 test_gpu_retirement103 test_gpu_copy_quarantine103 test_native_debug103 test_native_debug_retirement103 test_stage_timing103 test_frame_trace103; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
python3 -B -m unittest discover -s tests -p 'test_acceptance103.py' -v
python3 -B tests/test_acceptance103_faults.py --out "$EVIDENCE/faults"
python3 -B -m unittest discover -s packaging/v110 -p 'test_*.py' -v
