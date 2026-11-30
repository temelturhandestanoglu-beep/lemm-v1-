set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/gl"
mkdir -p "$EVIDENCE"
for test in test_gl_child_lifetime22 test_child_diagnostics test_native_guides162; do
  python3 -B "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
