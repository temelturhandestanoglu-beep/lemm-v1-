set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release238"
mkdir -p "$EVIDENCE"
c++ -std=c++20 -O2 -ffast-math -IOptiScaler tests/daniel_fast_policy.cpp -o "$EVIDENCE/daniel-fast-policy"
"$EVIDENCE/daniel-fast-policy"
c++ -std=c++20 -Wall -Wextra -Werror \
  -Iexternal/FidelityFX-SDK/sdk/tools/ffx_shader_compiler/libs/agilitysdk/include \
  -IOptiScaler/dlssnr/backend tests/daniel_fast_frame.cpp -o "$EVIDENCE/daniel-fast-frame"
"$EVIDENCE/daniel-fast-frame" transfer
"$EVIDENCE/daniel-fast-frame" alias
python3 -B tests/test_daniel_carrier_resource_identity.py --out "$EVIDENCE/daniel-carrier-identity"
python3 -B tests/test_daniel_integrated_paths238.py --out "$EVIDENCE/daniel-integrated-paths"
python3 -B tests/test_vk_present_queue_family238.py --out "$EVIDENCE/vulkan-present-queue"
python3 -B tests/test_fg_nr_combinations238.py --out "$EVIDENCE/fg-nr-combinations"
python3 -B -m unittest discover -s packaging/v2382 -p 'test_*.py' -v
