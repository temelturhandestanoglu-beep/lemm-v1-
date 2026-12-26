#!/usr/bin/env bash
# Run from repository root after the existing V3 shader build. No installation, no product writes.
set -euo pipefail
base=${1:?V3 shader directory or --compile-only}
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum -c arastirma/sade-v4/v3.sha256
lab=arastirma/sade-v4/lab
core=third_party/mochizuki/windows/src/core
fast=third_party/mochizuki/windows/shaders/renodx-fast
python3 -B "$lab/make.py" "$tmp"
sed -n '/^int main(/q;p' "$lab/test.cpp" > "$tmp/lab.inc"
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests \
    "$here/follow.cpp" "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/test"
if [[ $base == --compile-only ]]; then echo "KBUILD C++ fixture linked, no Vulkan execution";exit 0;fi
python3 -B "$here/make.py" "$tmp"
for v in raw full center blend;do
  mkdir "$tmp/$v"
  cp "$base"/*.spv "$tmp/$v/"
  for style in base ga; do
    opts=(); suffix=''
    if [[ $style == ga ]];then opts=(-DNR_STYLE_GRADE_CLOSED); suffix=_ga; fi
    out="$tmp/$v/renodx_il_sade$suffix.spv"
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE "${opts[@]}" -I"$fast" "$tmp/$v.comp" -o "$out"
    spirv-val --target-env vulkan1.3 "$out"
  done
done
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
flags=()
if [[ ${EDIT:-base} == alt ]];then flags=(-DALTERNATE_EDIT);fi
glslangValidator -V --target-env vulkan1.3 "${flags[@]}" tests/fast217.comp -o "$tmp/net.spv"
spirv-val --target-env vulkan1.3 "$tmp/net.spv"
echo "KSTART ${EDIT:-base}"
"$tmp/test" "$tmp/net.spv" "$base" "$tmp/raw" "$tmp/full" "$tmp/center" "$tmp/blend" 2>&1 | tee "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log";then exit 1;fi
[[ $(grep -c '^KROW ' "$tmp/log") == 130 && $(grep -c '^KACTIVE ' "$tmp/log") == 4 ]]
grep -q '^KDONE 3600 frames 26 scenes 4 protected' "$tmp/log"
