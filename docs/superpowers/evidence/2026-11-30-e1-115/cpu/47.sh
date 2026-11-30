set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release110"
mkdir -p "$EVIDENCE"
python3 -B tests/test_custom_fg_runtime.py --out "$EVIDENCE/custom-fg-runtime"
python3 -B tests/test_nvngx_vulkan_hud110.py --out "$EVIDENCE/vulkan-hud"
