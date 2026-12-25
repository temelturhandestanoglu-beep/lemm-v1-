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
# The fill as the shared pair has it: with it Sade must show the network the pair's own input.
make_kind pyramid 's/^const int kRings = 24;/const int kRings = 0;/'
# What the network is shown, method switches and missing files on the fixture's own size, the first of them on an odd one too (step
# 0's pyramid ends in the middle of a group there, on every level); the scenes on one five times the fixture's.
for size in '128 72' '131 75' '640 360'; do
    read -r width height <<< "$size"
    build "$width" "$height"
    "$tmp/sade217-$width" "$tmp/net.spv" "$1" "$tmp/pyramid" 2>&1 | tee -a "$tmp/log"
done
# The settled wall's places are read once for a group of blocks, and step 1's nine places once for a group of pixels. At sizes
# with all five grids in use, with blocks of 8 and of 16 pixels: the same picture as with a shader that reads them one by one
# (apart: step 2's in place of the group's; step 1's, the blocks' lines and what a pixel reads at its own place beside them: a value
# that is not the same to the bit spoils the picture),
# and another one where the group's places are mixed up (shifted).
make_kind apart 's/^bool together(int g) { return .*; }/bool together(int g) { return false; }/' \
    's/^uint g_place\[9\];$/uint g_place[9];\nivec2 place_of(uint at) { for (int k = 0; k < 9; ++k) if (at == g_place[k]) return clamp(ivec2(gl_GlobalInvocationID.xy) + kAround[k], ivec2(0), ivec2(pc.size) - 1); return ivec2(0); }\nfloat usable_there(ivec2 c);/' \
    's/^vec4 now_at(uint at) { return \(.*\); }$/vec4 now_at(uint at) { const vec4 kept = \1; const ivec2 c = place_of(at); return kept == halves(vec4(measured(c, imageLoad(Proxy, c).rgb), clamp(imageLoad(Trust, c).r, 0.0, 1.0))) ? kept : vec4(5.0); }/' \
    's/^vec4 own_at(uint at) { return \(.*\); }$/vec4 own_at(uint at) { const vec4 kept = \1; const ivec2 c = place_of(at); vec4 own = pair_at(pc.slot, c); const float lost = pair_at(1u - pc.slot, c).a; if (lost > own.a) own.a = joined_late(own.a, lost, usable_there(c)); return kept == halves(own) ? kept : vec4(5.0); }/' \
    's/^    colour = vec3(unpackHalf2x16(s_mem\[at + 4u\]), b\.x); was = .*$/&\n    const ivec2 c = place_of(at); if (colour != imageLoad(Proxy, c).rgb || was != pair_at(1u - pc.slot, c).rgb) colour = was = vec3(5.0);/' \
    's/^            a = g_raw; .*$/&\n            if (g_raw != imageLoad(Raw, ip) || (pc.slot != 0u \&\& g_into != imageLoad(Put, ip).rgb) || g_moves != texelFetch(Motion, ivec2(pc.mbase + min(uvec2((vec2(ip) + 0.5) * vec2(pc.mgrid) \/ vec2(pc.size)), pc.mgrid - 1u)), 0).xy) a = vec4(5.0);/' \
    's/^    const vec2 ridge = max(c - max(a, b), min(a, b) - c);$/    const ivec2 ip = ivec2(gl_GlobalInvocationID.xy), hi = ivec2(pc.size) - 1;\n    const vec4 beside = vec4(dot(imageLoad(Proxy, max(ip - ivec2(1, 0), ivec2(0))).rgb, y), dot(imageLoad(Proxy, max(ip - ivec2(0, 1), ivec2(0))).rgb, y), dot(imageLoad(Proxy, min(ip + ivec2(1, 0), hi)).rgb, y), dot(imageLoad(Proxy, min(ip + ivec2(0, 1), hi)).rgb, y));\n    if (any(greaterThan(abs(beside - vec4(a, b)), vec4(1e-5)))) return 5.0;\n&/' \
    's/^vec2 g_part\[4\];.*$/&\nivec3 g_direct[4];/' \
    's/^        g_from\[k\] = side() == 16 ? .*$/&\n        g_direct[k] = ivec3(16 * block, int(i));/' \
    's/^    return vec4(unpackHalf2x16(s_mem\[a\]), unpackHalf2x16(s_mem\[a + 1u\]));$/    const vec4 kept = vec4(unpackHalf2x16(s_mem[a]), unpackHalf2x16(s_mem[a + 1u])); return kept == line_kept(g_direct[k].xy, g_direct[k].z + l, t) ? kept : vec4(5.0);/'
make_kind shifted 's/^        const uint at = 9u \* (gl_LocalInvocationIndex + 256u \* uint(k));$/        const uint at = 9u * (gl_LocalInvocationIndex + 255u * uint(k));/'
for size in '704 400' '1472 480'; do
    read -r width height <<< "$size"
    build "$width" "$height"
    "$tmp/sade217-$width" "$tmp/net.spv" "$1" "$tmp/apart" "$tmp/shifted" 2>&1 | tee -a "$tmp/log"
done
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
