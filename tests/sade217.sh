#!/usr/bin/env bash
# Linux, from the repository root. Usage: bash tests/sade217.sh current-spv (as reno_gpu216_vk.sh compiles it).
set -euo pipefail
[[ $# == 1 ]] || { echo "Usage: bash tests/sade217.sh current-spv" >&2; exit 2; }
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
core=third_party/mochizuki/windows/src/core
build() {   # width height: the test on pictures of that size
    sed -e "s/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = $1, H = $2,/" \
        -e "s/W==128 \&\& H==72/W==$1 \&\& H==$2/" -e 's/^int main(/int fast217Main(/' tests/fast217.cpp > "$tmp/fast217_fixture.inc"
    grep -q "^constexpr unsigned W = $1, H = $2," "$tmp/fast217_fixture.inc"
    "${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I"$tmp" -Itests \
        tests/sade217.cpp "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/sade217-$1"
}
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o "$tmp/net.spv"
# What the network is shown, method switches and missing files on the fixture's own size; the scenes on one five times that.
for size in '128 72' '640 360'; do
    read -r width height <<< "$size"
    build "$width" "$height"
    "$tmp/sade217-$width" "$tmp/net.spv" "$1" 2>&1 | tee -a "$tmp/log"
done
# The settled wall's places are read once for a group of blocks, and step 1's nine places once for a group of pixels. At sizes
# with all five grids in use, with blocks of 8 and of 16 pixels: the same picture as with a shader that reads them one by one
# (apart), and another one where the group's places are mixed up (shifted).
fast=third_party/mochizuki/windows/shaders/renodx-fast
make_kind() {
    local kind=$1; shift
    mkdir "$tmp/$kind"
    cp "$spv"/*.spv "$tmp/$kind/"
    cp "$fast/il.comp" "$tmp/$kind/il.comp"
    for change in "$@"; do
        cp "$tmp/$kind/il.comp" "$tmp/$kind/before.comp"
        sed -i "$change" "$tmp/$kind/il.comp"
        if cmp -s "$tmp/$kind/before.comp" "$tmp/$kind/il.comp"; then echo "il.comp has no line for '$kind': $change" >&2; exit 1; fi
    done
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE "-I$fast" "$tmp/$kind/il.comp" -o "$tmp/$kind/renodx_il_sade.spv"
    glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DNR_STYLE_GRADE_CLOSED "-I$fast" "$tmp/$kind/il.comp" -o "$tmp/$kind/renodx_il_sade_ga.spv"
}
spv=$1
make_kind apart 's/^bool together(int g) { return .*; }/bool together(int g) { return false; }/' \
    's/^vec4 now_at(uint at) { .*}$/ivec2 place_of(uint at) { for (int k = 0; k < 9; ++k) if (at == g_place[k]) return clamp(ivec2(gl_GlobalInvocationID.xy) + kAround[k], ivec2(0), ivec2(pc.size) - 1); return ivec2(0); }\nvec4 now_at(uint at) { return imageLoad(Hist, place_of(at)); }/' \
    's/^vec4 own_at(uint at) { .*}$/vec4 own_at(uint at) { return imageLoad(D2, place_of(at)); }/' \
    's/^    const vec2 b = unpackHalf2x16(s_mem\[at + 5u\]);$/    const ivec2 c = place_of(at);/' \
    's/^    colour = vec3(unpackHalf2x16(s_mem\[at + 4u\]), b\.x); was = .*$/    colour = (pc.flags \& 268435456u) != 0u ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb; was = pair_ld(1u - pc.slot, c);/'
make_kind shifted 's/^        const uint at = 9u \* uint(j);$/        const uint at = 9u * uint(j > 255 ? j - 1 : j);/'
for size in '704 400' '1472 480'; do
    read -r width height <<< "$size"
    build "$width" "$height"
    "$tmp/sade217-$width" "$tmp/net.spv" "$1" "$tmp/apart" "$tmp/shifted" 2>&1 | tee -a "$tmp/log"
done
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
