set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release110"
mkdir -p "$EVIDENCE"
python3 -B tests/test_mochi110_settings.py --out "$EVIDENCE/settings"
python3 -B tests/test_mochi110_model_writers.py --out "$EVIDENCE/model-writers"
python3 -B tests/test_mochi_live_settings.py --out "$EVIDENCE/live-settings"
python3 -B tests/test_mochi_live_values.py --out "$EVIDENCE/live-values"
python3 -B tests/test_mochi010_menu_replay.py --out "$EVIDENCE/official-menu"
python3 -B tests/test_mochi_native_menu_semantics.py --out "$EVIDENCE/official-menu-semantics"
python3 -B -m unittest discover -s tests -p 'test_mochi110_feature_controls.py' -v
python3 -B tests/test_mochi110_config_snapshot.py --out "$EVIDENCE/config-snapshot"
python3 -B tests/test_mochi110_native_config.py --out "$EVIDENCE/native-config"
python3 -B tests/test_mochi110_runtime_safety.py
python3 -B tests/test_mochi110_allocation_rollback.py --out "$EVIDENCE/allocation-rollback"
python3 -B tests/test_renodx_interleaved_hf3.py --out "$EVIDENCE/interleaved-preparation-hf3"
python3 -B tests/test_hf3_interleaved_admission.py --out "$EVIDENCE/interleaved-admission-hf3"
python3 -B tests/test_mochi110_composition_ownership.py --out "$EVIDENCE/composition-ownership"
python3 -B tests/test_mochi110_xefg_reset_order.py --out "$EVIDENCE/xefg-native-reset-order"
python3 -B tests/test_mochi110_xefg_optional_frames.py --out "$EVIDENCE/xefg-optional-frames"
python3 -B tests/test_mochi110_xefg_status.py --out "$EVIDENCE/xefg-native-status"
python3 -B tests/test_mochi110_xefg_admission_status.py --out "$EVIDENCE/xefg-admission-status"
python3 -B tests/test_mochi110_hotfix_geometry.py --out "$EVIDENCE/hotfix-geometry"
python3 -B tests/test_mochi110_hotfix_hooks.py --out "$EVIDENCE/hotfix-hooks"
python3 -B tests/test_daniel_carrier_isolation.py --out "$EVIDENCE/daniel-carrier-isolation"
python3 -B tests/test_daniel_carrier_isolation.py --standalone --out "$EVIDENCE/daniel-carrier-standalone"
for test in mochi110_native_owner mochi110_native_receipts mochi110_native_network test_mochi110_native_states test_mochi110_route_gate mochi110_removed_models; do
  c++ -std=c++20 -O2 -g -pthread -fsanitize=undefined -fno-sanitize-recover=all -I. -Iexternal/vulkan/include -Ithird_party/mochizuki/windows/src/core "tests/$test.cpp" -o "$EVIDENCE/$test"
  "$EVIDENCE/$test"
done
python3 -B -m unittest discover -s tests -p 'test_mochi110_source.py' -v
