set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22"
mkdir -p "$EVIDENCE"
for test in test_mochizuki_idle_owner test_lmxxf_own_submit test_foveation_present; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
python3 -B tests/pre_sr_admission_140.py 2>&1 | tee "$EVIDENCE/pre-sr-admission.log"
