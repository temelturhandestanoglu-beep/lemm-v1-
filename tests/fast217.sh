#!/usr/bin/env bash
# Linux, from repository root. Compile from source or use precompiled RenoDX directories.
set -euo pipefail
if (( $# < 1 || $# > 2 )); then
    echo "Usage: bash tests/fast217.sh current-spv [prior-spv | --prior-auto]" >&2
    exit 2
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
core=third_party/mochizuki/windows/src/core
if [[ "${2:-}" == --prior-auto ]]; then
    fast=third_party/mochizuki/windows/shaders/renodx-fast
    mkdir "$tmp/prior"
    cp "$1"/*.spv "$tmp/prior/"
    git show "4b70075082a1e4716c539b0d56aac73edeeb8408:$fast/il.comp" > "$tmp/il.comp"
    glslangValidator -V --target-env vulkan1.3 "-I$fast" "$tmp/il.comp" -o "$tmp/prior/renodx_il.spv"
    glslangValidator -V --target-env vulkan1.3 -DNR_STYLE_GRADE_CLOSED "-I$fast" "$tmp/il.comp" -o "$tmp/prior/renodx_il_ga.spv"
    mkdir "$tmp/default"
    cp "$1"/*.spv "$tmp/default/"
    git show "7c08ee452aca8a351d7e0329cb8e290e9546d0ef:$fast/il.comp" > "$tmp/il.comp"
    git show "7c08ee452aca8a351d7e0329cb8e290e9546d0ef:$fast/st_apply.comp" > "$tmp/st_apply.comp"
    glslangValidator -V --target-env vulkan1.3 "-I$fast" "$tmp/il.comp" -o "$tmp/default/renodx_il.spv"
    glslangValidator -V --target-env vulkan1.3 -DNR_STYLE_GRADE_CLOSED "-I$fast" "$tmp/il.comp" -o "$tmp/default/renodx_il_ga.spv"
    glslangValidator -V --target-env vulkan1.3 "-I$fast" "$tmp/st_apply.comp" -o "$tmp/default/renodx_st_apply.spv"
    set -- "$1" "$tmp/prior" "$tmp/default"
fi
glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o "$tmp/net.spv"
glslangValidator -V --target-env vulkan1.3 -DALTERNATE_EDIT tests/fast217.comp -o "$tmp/alternate.spv"
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" \
    tests/fast217.cpp "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/compare"
# Prevent research overrides from silently changing method, motion trust, depth or fill.
for key in ${!NR_IL_@}; do unset "$key"; done
"$tmp/compare" "$tmp/net.spv" "$@" 2>&1 | tee "$tmp/log"
echo 'Alternate colour response and smoothing kernel'
"$tmp/compare" "$tmp/alternate.spv" "$@" 2>&1 | tee -a "$tmp/log"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
