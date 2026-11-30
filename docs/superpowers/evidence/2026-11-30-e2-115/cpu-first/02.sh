set -euo pipefail
EVIDENCE="$RUNNER_TEMP/alpha11-236"
mkdir -p "$EVIDENCE"
python3 tests/test_fg_owned_proxy236.py --out "$EVIDENCE/owned-proxy"
python3 tests/test_vk_fg_images236.py --out "$EVIDENCE/vulkan-images"
