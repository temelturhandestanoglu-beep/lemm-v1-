#!/usr/bin/env bash
# Linux, from the repository root. Usage: bash tests/sade217.sh current-spv (as reno_gpu216_vk.sh compiles it).
set -euo pipefail
[[ $# == 1 ]] || { echo "Usage: bash tests/sade217.sh current-spv" >&2; exit 2; }
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
core=third_party/mochizuki/windows/src/core
sed 's/^int main(/int fast217Main(/' tests/fast217.cpp > "$tmp/fast217_fixture.inc"
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests \
    tests/sade217.cpp "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/sade217"
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o "$tmp/net.spv"
"$tmp/sade217" "$tmp/net.spv" "$1" 2>&1 | tee "$tmp/log"
# The settled wall's places are read once for a group of pixels. At a size with all five grids in use: the same picture as
# with a shader whose pixels read for themselves (apart), and another one where the group's places are mixed up (shifted).
fast=third_party/mochizuki/windows/shaders/renodx-fast
sed -i -e 's/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = 640, H = 360,/' \
    -e 's/W==128 && H==72/W==640 \&\& H==360/' "$tmp/fast217_fixture.inc"
grep -q '^constexpr unsigned W = 640, H = 360,' "$tmp/fast217_fixture.inc"
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests \
    tests/sade217.cpp "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/sade217-large"
make_kind() {
    mkdir "$tmp/$1"
    cp "$spv"/*.spv "$tmp/$1/"
    sed "$2" "$fast/il.comp" > "$tmp/$1/il.comp"
    if cmp -s "$fast/il.comp" "$tmp/$1/il.comp"; then echo "il.comp has no line for '$1'" >&2; exit 1; fi
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE "-I$fast" "$tmp/$1/il.comp" -o "$tmp/$1/renodx_il_sade.spv"
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DNR_STYLE_GRADE_CLOSED "-I$fast" "$tmp/$1/il.comp" -o "$tmp/$1/renodx_il_sade_ga.spv"
}
spv=$1
make_kind apart 's/return cell >= 5\.0;/return false;/'
make_kind shifted 's/s_n\[j\] = q\.n; s_colour\[j\] = q\.colour; s_was\[j\] = q\.was;/s_n[j ^ 1u] = q.n; s_colour[j ^ 1u] = q.colour; s_was[j ^ 1u] = q.was;/'
"$tmp/sade217-large" "$tmp/net.spv" "$1" "$tmp/apart" "$tmp/shifted" 2>&1 | tee -a "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
