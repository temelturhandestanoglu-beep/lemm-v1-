set -euo pipefail
EVIDENCE="$RUNNER_TEMP/release236"
mkdir -p "$EVIDENCE"
python3 -B tests/test_ci_software_vulkan2381.py
dxc=${LEMMYLEVNI_DXC:-}
if [[ -z "$dxc" ]]; then
  export TRUST_TOOLS="$RUNNER_TEMP/release236-dxc"
  python3 -B - <<'PY'
import hashlib, json, os, tarfile, urllib.request
from pathlib import Path
pin = json.loads(Path('packaging/toolchain/locks/dxc-lock.json').read_text())
root = Path(os.environ['TRUST_TOOLS'])
root.mkdir()
request = urllib.request.Request(pin['browser_download_url'], headers={'User-Agent': 'Lemmylevni-pinned-DXC'})
with urllib.request.urlopen(request, timeout=120) as stream:
    data = stream.read(32 * 1024 * 1024)
if 'sha256:' + hashlib.sha256(data).hexdigest() != pin['digest']:
    raise RuntimeError('DXC download identity differs')
archive = root / 'dxc.tar.gz'
archive.write_bytes(data)
with tarfile.open(archive) as stream:
    stream.extractall(root, filter='data')
PY
  dxc="$TRUST_TOOLS/bin/dxc"
fi
select_software_icd() {
  local candidate
  for candidate in /usr/share/vulkan/icd.d/lvp_icd.x86_64.json \
                   /usr/share/vulkan/icd.d/lvp_icd.json \
                   /usr/lib/chromium/vk_swiftshader_icd.json; do
    if [[ -f "$candidate" ]]; then printf '%s\n' "$candidate"; return 0; fi
  done
  return 1
}
icd=${LEMMYLEVNI_VULKAN_ICD:-}
if [[ -z "$icd" ]]; then
  icd=$(select_software_icd) || icd=''
fi
if [[ ! -f "$icd" && "${GITHUB_ACTIONS:-}" == 'true' && -z "${LEMMYLEVNI_VULKAN_ICD:-}" ]]; then
  sudo apt-get update -qq
  sudo apt-get install -y libvulkan1 mesa-vulkan-drivers
  icd=$(select_software_icd) || icd=''
fi
if [[ ! -x "$dxc" ]]; then
  echo "F5 Trust requires the verified DXC executable: $dxc" >&2
  exit 1
fi
if [[ ! -f "$icd" ]]; then
  echo "F5 Trust requires an installed software Vulkan ICD: $icd" >&2
  exit 1
fi
sha256sum "$dxc" "$icd"
python3 -B tests/test_f5_depthless_trust.py --dxc "$dxc" --icd "$icd" \
  --out "$EVIDENCE/f5-depthless-trust" 2>&1 | tee "$EVIDENCE/f5-depthless-trust.log"
