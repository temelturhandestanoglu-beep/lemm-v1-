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
frozen=
if [[ "${2:-}" == --prior-auto ]]; then
    fast=third_party/mochizuki/windows/shaders/renodx-fast
    # Same current host and other kernels for both IL comparisons. The first
    # protects the original quality gains, the second isolates the new repair.
    build_il_reference() {
        local ref=$1 target=$2
        mkdir "$target"
        cp "$3"/*.spv "$target/"
        git show "$ref:$fast/il.comp" > "$target/il.comp"
        glslangValidator -V --target-env vulkan1.3 "-I$fast" "$target/il.comp" -o "$target/renodx_il.spv"
        glslangValidator -V --target-env vulkan1.3 -DNR_STYLE_GRADE_CLOSED "-I$fast" "$target/il.comp" -o "$target/renodx_il_ga.spv"
    }
    build_il_reference 4b70075082a1e4716c539b0d56aac73edeeb8408 "$tmp/prior" "$1"
    build_il_reference cd78fe0f451144da61d0c6a0559ebc48819ad0e5 "$tmp/before" "$1"
    # Rebuild an independent, immutable 2.00 reference. No candidate kernel, header,
    # test scene or compiled SPIR-V is copied into the original 7c08ee4 tree.
    ac=7c08ee452aca8a351d7e0329cb8e290e9546d0ef
    frozen="$tmp/frozen"
    mkdir "$frozen"
    git archive "$ac" -- "$core" third_party/mochizuki/windows/shaders/rdna4/include \
        third_party/mochizuki/windows/shaders/{renodx,renodx-prep,renodx-fast} \
        tools/build-mochizuki-renodx.py tests/{fast217.cpp,fast217.comp,reno_gpu216_vk.cpp} |
        tar -x -C "$frozen"
    (
        cd "$frozen"
        python3 -I -B - "$(command -v slangc)" "$(command -v glslangValidator)" <<'PY'
from pathlib import Path
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("baseline", "tools/build-mochizuki-renodx.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
build.slangc = lambda _: Path(sys.argv[1])
build.main("third_party/mochizuki", "../default", "scratch", sys.argv[2])
PY
        glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o net.spv
        glslangValidator -V --target-env vulkan1.3 -DALTERNATE_EDIT tests/fast217.comp -o alternate.spv
        # Keep the original run(), uploader, network, scene generation and RGB readback intact.
        sed 's/^int main(/int preSliderMain(/' tests/fast217.cpp > tests/ac_fixture.inc
    )
    "${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" \
        -I"$frozen/tests" -I"$frozen/$core" -x c++ tests/fast217_reference.cpp.in \
        "$frozen/$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/ac-reference"
    set -- "$1" "$tmp/prior" "$tmp/default"
fi
glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o "$tmp/net.spv"
glslangValidator -V --target-env vulkan1.3 -DALTERNATE_EDIT tests/fast217.comp -o "$tmp/alternate.spv"
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" \
    tests/fast217.cpp "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/compare"
# Prevent research overrides from silently changing method, motion trust, depth or fill.
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
for kernel in net alternate; do
    echo "Surrogate $kernel"
    "$tmp/compare" "$tmp/$kernel.spv" "$1" --reveal 2>&1 | tee -a "$tmp/log"
    extra=()
    if [[ -n "$frozen" ]]; then
        rgb="$tmp/$kernel.rgb"
        "$tmp/ac-reference" "$frozen/$kernel.spv" "$tmp/default" "$rgb" 2>&1 | tee -a "$tmp/log"
        extra=("$rgb" "$tmp/before")
    fi
    "$tmp/compare" "$tmp/$kernel.spv" "$@" "${extra[@]}" 2>&1 | tee -a "$tmp/log"
done
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
