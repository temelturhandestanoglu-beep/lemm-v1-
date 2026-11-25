set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release2381"
mkdir -p "$EVIDENCE"
python3 -B tests/test_daniel_gpu_order2381.py --out "$EVIDENCE/daniel-gpu-order"
