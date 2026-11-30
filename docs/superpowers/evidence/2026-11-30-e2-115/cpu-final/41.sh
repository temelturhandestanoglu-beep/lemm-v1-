set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release2381"
mkdir -p "$EVIDENCE"
python3 -B tests/test_nr_live_state2381.py --out "$EVIDENCE/nr-live-state"
python3 -B tests/test_nr_live_adapter2381.py --out "$EVIDENCE/nr-live-adapter"
python3 -B tests/test_nr_prepare2381.py --out "$EVIDENCE/nr-prepare"
python3 -B tests/test_daniel_live2381.py --out "$EVIDENCE/daniel-live-demand"
python3 -B tests/test_nr_dualfeature_geometry2381.py --out "$EVIDENCE/nr-dualfeature-geometry"
select_software_icd() {
  local candidate
  for candidate in /usr/share/vulkan/icd.d/lvp_icd.x86_64.json \
                   /usr/share/vulkan/icd.d/lvp_icd.json \
                   /usr/lib/chromium/vk_swiftshader_icd.json; do
    if [[ -f "$candidate" ]]; then printf '%s\n' "$candidate"; return 0; fi
  done
  return 1
}
icd=${LEMMYLEVNI_TEST_VK_ICD:-${LEMMYLEVNI_VULKAN_ICD:-}}
if [[ -z "$icd" ]]; then
  icd=$(select_software_icd) || icd=''
fi
if [[ ! -f "$icd" && "${GITHUB_ACTIONS:-}" == 'true' && -z "${LEMMYLEVNI_TEST_VK_ICD:-}${LEMMYLEVNI_VULKAN_ICD:-}" ]]; then
  sudo apt-get update -qq
  sudo apt-get install -y libvulkan1 mesa-vulkan-drivers
  icd=$(select_software_icd) || icd=''
fi
if [[ ! -f "$icd" ]]; then
  echo "NR timing requires an installed software Vulkan ICD: $icd" >&2
  exit 1
fi
sha256sum "$icd"
LEMMYLEVNI_TEST_VK_ICD="$icd" python3 -B tests/test_nr_completion_155.py --out "$EVIDENCE/nr-completion"
