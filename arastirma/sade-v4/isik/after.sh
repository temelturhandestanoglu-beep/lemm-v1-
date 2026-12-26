#!/usr/bin/env bash
# Run at repository root with precompiled unmodified V3 and research shader directories.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sha256sum -c arastirma/sade-v4/v3.sha256
lab=arastirma/sade-v4/lab
core=third_party/mochizuki/windows/src/core
python3 -B "$lab/make.py" "$tmp"
sed -n '/^int main(/q;s/^void paintLab(/void paintBase(/;p' "$lab/test.cpp" > "$tmp/lab.inc"
opts=()
if [[ ${SADE_LIGHT_AGES:-0} == 1 ]]; then opts+=(-DSADE_LIGHT_AGES); fi
"${CXX:-g++}" "${opts[@]}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests \
    "$here/after.cpp" "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/after"
"$tmp/after" --self-check
if [[ ${1:-} == --compile-only ]];then echo 'ABUILD linked, no Vulkan execution';exit 0;fi
[[ $# == 5 ]] || { echo 'after.sh V3_dir hybrid_dir candidate1_dir candidate2_dir candidate3_dir' >&2;exit 2; }
for dir in "$@"; do
    [[ -s "$dir/renodx_il_sade.spv" && -s "$dir/renodx_il_sade_ga.spv" ]]
done
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
flags=()
case ${EDIT:-base} in
    base) ;;
    alt) flags=(-DALTERNATE_EDIT);;
    *) exit 2;;
esac
glslangValidator -V --target-env vulkan1.3 "${flags[@]}" tests/fast217.comp -o "$tmp/net.spv"
spirv-val --target-env vulkan1.3 "$tmp/net.spv"
echo "ASTART ${EDIT:-base}"
"$tmp/after" "$tmp/net.spv" "$@" 2>&1 | tee "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log";then exit 1;fi
[[ $(grep -c '^AROW ' "$tmp/log") == 90 && $(grep -c '^ALOCK ' "$tmp/log") == 2 ]]
grep -q '^ADONE 2400 frames 18 scenes' "$tmp/log"
