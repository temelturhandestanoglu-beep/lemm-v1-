#!/usr/bin/env bash
set -euo pipefail
base=${1:?path to RenoDX shaders or --compile-only}
here=arastirma/sade-v4/one
core=third_party/mochizuki/windows/src/core
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum -c arastirma/sade-v4/v3.sha256
python3 -B arastirma/sade-v4/lab/make.py "$tmp"
sed -i 's/stage.set(s);/stage.set(study::direct(s,route));/' "$tmp/stage.inc"
test "$(grep -Fc 'stage.set(study::direct(s,route));' "$tmp/stage.inc")" = 1
sed '/^int main(/,$d' arastirma/sade-v4/lab/test.cpp > "$tmp/lab.inc"
opts=(-std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests)
g++ "${opts[@]}" "$here/controls.cpp" -o "$tmp/controls"
"$tmp/controls"
g++ "${opts[@]}" "$here/study.cpp" "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/test"
if [[ $base == --compile-only ]]; then exit 0; fi
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
flags=()
if [[ ${EDIT:-base} == alt ]]; then flags=(-DALTERNATE_EDIT); fi
glslangValidator -V --target-env vulkan1.3 "${flags[@]}" tests/fast217.comp -o "$tmp/net.spv"
"$tmp/test" "$tmp/net.spv" "$base" 2>&1 | tee "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then exit 1; fi
