set -euo pipefail
EVIDENCE="$RUNNER_TEMP/stabilization-s9"
mkdir -p "$EVIDENCE"
for test in test_f5_photo_cost_s9 test_smooth_region163 test_f5_guide_safety test_f5_repaired_admission test_f5_continuity test_f5_preparation_hf6 test_present_guide_safety test_guide_completion_hf5 test_present_submission_lifetime test_f5_history_reuse_s9 test_ffx_guide_gap test_guide_export_diagnostics; do
  python3 "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
python3 tests/test_f5_smooth_bytecode163.py 2>&1 | tee "$EVIDENCE/test_f5_smooth_bytecode163.log"
python3 tests/source_continuity_140.py 2>&1 | tee "$EVIDENCE/source_continuity_140.log"
python3 -B tests/xefg_cut_event_140.py 2>&1 | tee "$EVIDENCE/xefg-clean-recovery.log"
