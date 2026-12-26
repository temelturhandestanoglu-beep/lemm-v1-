#!/usr/bin/env bash
# Run from repository root. Caller supplies the V3 .spv directory and EDIT=base or EDIT=alt.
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
# Check pass numbers in the temporary callback, never infer A/B from parity without this.
sed -i '/tap.take(calls++, p.image);/i\            require(pass==(i ? i%2u : calls), "unexpected pass order");' "$tmp/stage.inc"
[[ $(grep -c 'unexpected pass order' "$tmp/stage.inc") == 1 ]]
sed -n '/^int main(/q;s/^void paintLab(/void paintBase(/;p' "$lab/test.cpp" > "$tmp/lab.inc"
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests \
    "$here/inject.cpp" "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/test"
"$tmp/test" --self-check
if [[ $base == --compile-only ]];then echo "IBUILD C++ fixture linked, no Vulkan execution";exit 0;fi
flags=()
case ${EDIT:-base} in
  base) ;;
  alt) flags=(-DALTERNATE_EDIT);;
  *) echo "Invalid EDIT" >&2;exit 1;;
esac
python3 -B "$here/make.py" "$tmp"
paths=("$base")
for v in v3_fault {raw,blend,spatial,balanced}_{clean,fault};do
  mkdir "$tmp/$v"
  paths+=("$tmp/$v")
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
glslangValidator -V --target-env vulkan1.3 "${flags[@]}" tests/fast217.comp -o "$tmp/net.spv"
spirv-val --target-env vulkan1.3 "$tmp/net.spv"
echo "ISTART ${EDIT:-base}"
"$tmp/test" "$tmp/net.spv" "${paths[@]}" 2>&1 | tee "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log";then exit 1;fi
[[ $(grep -c '^ICOLOR ' "$tmp/log") == 35 && $(grep -c '^IROW ' "$tmp/log") == 35 && $(grep -c '^IACTIVE ' "$tmp/log") == 5 && $(grep -c '^ILOCK ' "$tmp/log") == 2 ]]
grep -q '^IDONE 240 frames' "$tmp/log"
