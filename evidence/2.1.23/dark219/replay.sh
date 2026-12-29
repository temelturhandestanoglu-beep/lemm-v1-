#!/usr/bin/env bash
# Additional, isolated diagnostics. The complete tests/dark219.sh is still required.
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
work=${1:?pass a new working directory}
mkdir "$work"
cd "$work"
export TMPDIR=$PWD XDG_CACHE_HOME=$PWD/cache MESA_SHADER_CACHE_DIR=$PWD/cache
here=$PWD
old=5dba0cd57ce243dc2ac42d4a2297559881c7886e
base=63312fbb6eed0e4ce8f803119dc171c88f5ac9be
candidate=9564f7aed1b179fce55e5866e81463a265eec311
paths=(third_party/mochizuki/windows/src/core third_party/mochizuki/windows/shaders/{renodx,renodx-prep,renodx-fast,rdna4/include} tools/build-mochizuki-renodx.py)
git -C "$repo" archive "$candidate" -- tests/{dark219.cpp,dark219.comp,fast217.cpp,reno_gpu216_vk.cpp} | tar -x
for ref in "$old" "$base" "$candidate"; do
  dir=${ref:0:8}
  if [[ "$ref" == "$candidate" ]]; then dir=${ref:0:7}; fi
  mkdir "$dir"
  git -C "$repo" archive "$ref" -- "${paths[@]}" | tar -x -C "$dir"
done
export LEMMYLEVNI_VULKAN_HEADERS=${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}
# The candidate and published shader trees and build tool must be identical for this replay.
diff -qr 63312fbb/third_party 9564f7a/third_party
cmp 63312fbb/tools/build-mochizuki-renodx.py 9564f7a/tools/build-mochizuki-renodx.py
glslangValidator -V --target-env vulkan1.3 tests/dark219.comp -o net.spv
sed -e 's/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = 384, H = 216,/' \
    -e 's/W==128 \&\& H==72/W==384 \&\& H==216/' -e 's/^int main(/int fast217Main(/' tests/fast217.cpp > fast217_fixture.inc
grep -q '^constexpr unsigned W = 384, H = 216,' fast217_fixture.inc
for ref in 5dba0cd5 63312fbb; do
  spv=new-spv
  if [[ "$ref" == 5dba0cd5 ]]; then spv=old-spv; fi
  (cd "$ref"
   python3 -IB - "$(command -v slangc)" "$(command -v glslangValidator)" "$here/$spv" <<'PY'
from pathlib import Path
import importlib.util, sys
spec = importlib.util.spec_from_file_location('engine', 'tools/build-mochizuki-renodx.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
build.slangc = lambda _: Path(sys.argv[1])
build.main('third_party/mochizuki', sys.argv[3], 'scratch', sys.argv[2])
PY
  )
done
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_SDR_INPLACE=1
test "$VK_INSTANCE_LAYERS" = VK_LAYER_KHRONOS_validation
test "$VK_LAYER_ENABLES" = VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
sed -e 's/^int main(/int dark219_main(/' tests/dark219.cpp > dark219.inc
cat > probe.cpp <<'CPP'
#include "dark219.inc"
int main(int argc, char** argv)
try {
  require(argc==5, "net.spv shader-dir clip-index output");
  option("NR_RENODX_ROBUST", "1");
  option("NR_RDX_CD", "0");
  option("NR_RENODX_PROF", "0");
  Gpu gpu;
  gpu.open(false);
  Surrogate net(gpu, argv[1]);
  const Case& one = Cases[std::stoi(argv[3])];
  auto clip = play(gpu, net, argv[2], one, Off, false);
  require(clip.shown.size()==Frames, "missing frame");
  std::ofstream out(argv[4], std::ios::binary);
  out.exceptions(std::ios::failbit|std::ios::badbit);
  for (auto& frame : clip.shown)
    out.write(reinterpret_cast<const char*>(frame.data()), std::streamsize(frame.size()));
  out.close();
  std::printf("Vulkan dark219: %s, %d frames\n", one.name, Frames);
  return 0;
} catch (const std::exception& e) {
  std::fprintf(stderr, "%s\n", e.what());
  return 1;
}
CPP
for ref in 5dba0cd5 63312fbb 9564f7a; do
    code="$ref"/third_party/mochizuki/windows/src/core
    g++ -std=c++20 -O2 -pthread -I"$LEMMYLEVNI_VULKAN_HEADERS" -I"$code" -I. -Itests probe.cpp "$code/nr_renodx.cpp" -l:libvulkan.so.1 -o "$ref/probe"
    spv=new-spv
    if [[ "$ref" == 5dba0cd5 ]]; then spv=old-spv; fi
    for idx in 3 2 4; do
        "$ref"/probe net.spv "$spv" "$idx" "$ref/$idx.bin" > "$ref/$idx.log" 2>&1
        echo "$ref $idx $(grep -c 'Validation Error' "$ref/$idx.log" || true) errors"
        tail -1 "$ref/$idx.log"
    done
done
for idx in 3 2 4; do cmp "63312fbb/$idx.bin" "9564f7a/$idx.bin"; done
python3 -IB - <<'PY'
from pathlib import Path
from hashlib import sha256
import json, re

def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()

checked = {'inputs': {p: digest(p) for p in [
    'tests/dark219.cpp', 'tests/fast217.cpp', 'tests/reno_gpu216_vk.cpp', 'tests/dark219.comp',
    'fast217_fixture.inc', 'probe.cpp', 'net.spv']}, 'engines': {}}
for ref in ('5dba0cd5','63312fbb','9564f7a'):
    core = Path(ref)/'third_party/mochizuki/windows/src/core'
    spv = Path('old-spv' if ref=='5dba0cd5' else 'new-spv')
    engine = checked['engines'][ref] = {
        'core_sha256': digest(core/'nr_renodx.cpp'),
        'look_sha256': digest(spv/'renodx_look_compose.spv'),
        'binary_sha256': digest(Path(ref)/'probe'), 'clips': {}}
    for idx in (3,2,4):
        log = Path(ref) / f'{idx}.log'
        clip = Path(ref) / f'{idx}.bin'
        data = log.read_text()
        assert '8 frames' in data and clip.stat().st_size == 8*384*216*3
        assert not re.search(r'SYNC-HAZARD|\bERROR\b', data)
        errors = re.findall(r'Validation Error: \[ (\S+) \]', data)
        warnings = re.findall(r'Validation Warning: \[ (\S+) \]', data)
        assert len(errors) == data.count('Validation Error')
        assert len(warnings) == data.count('Validation Warning')
        bindings = sorted(set(re.findall(r'Binding (\d+),', data)))
        if ref == '5dba0cd5' and idx in (3,4):
            assert set(errors) == {'VUID-vkCmdDispatch-format-07753'}
            assert set(re.findall('VUID-[a-zA-Z0-9_-]+', data)) == set(errors)
            assert set(warnings) <= {'Undefined-Value-StorageImage-FormatMismatch-ImageView'}
            assert bindings == ['14','15','16','17']
        else:
            assert not errors and not warnings and 'VUID-' not in data
        engine['clips'][str(idx)] = dict(log_sha256=digest(log), rgb_sha256=digest(clip),
            errors=len(errors), warnings=len(warnings), bindings=bindings)
Path('checks.json').write_text(json.dumps(checked, indent=2)+'\n')
print('Observed the historical VUID on both affected routes. Reference and candidate clear and identical.')
PY
