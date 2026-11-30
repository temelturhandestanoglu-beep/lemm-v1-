set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/round3/native-vulkan"
mkdir -p "$EVIDENCE"
python3 -B tests/test_native_vk_admission23.py --repo . --out "$EVIDENCE/replay" 2>&1 | tee "$EVIDENCE/replay.log"
