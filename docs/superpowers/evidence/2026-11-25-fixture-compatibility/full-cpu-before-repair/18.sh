set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release22/round3/vulkan-child"
mkdir -p "$EVIDENCE"
python3 -B tests/test_vk_child_lifetime23.py --repo . --out "$EVIDENCE/replay" 2>&1 | tee "$EVIDENCE/replay.log"
python3 -B tests/test_vk_parent_nr_lifetime23.py --repo . --out "$EVIDENCE/parent" 2>&1 | tee "$EVIDENCE/parent.log"
