set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release20"
mkdir -p "$EVIDENCE"
for test in test_xefg_nonblocking_admission_s12 test_daniel_nonblocking_config_s12 test_ngx_retirement_s12 test_ngx_retirement_s12_provider test_ngx_retirement_s12_dx11 test_daniel_shutdown_routes; do
  python3 "tests/$test.py" --out "$EVIDENCE/$test" 2>&1 | tee "$EVIDENCE/$test.log"
done
