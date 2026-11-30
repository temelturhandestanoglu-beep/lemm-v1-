set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release20"
mkdir -p "$EVIDENCE"
python3 tests/test_ffx_vulkan_query20.py --out "$EVIDENCE/ffx-vulkan-query" 2>&1 | tee "$EVIDENCE/ffx-vulkan-query.log"
