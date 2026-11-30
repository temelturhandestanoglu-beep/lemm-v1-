set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release231"
mkdir -p "$EVIDENCE"
python3 -B tests/test_nrvk_buffer_cleanup231.py --out "$EVIDENCE/nrvk-buffer231"
python3 -B tests/test_nr_product_runtime_cleanup231.py --out "$EVIDENCE/product-runtime231"
