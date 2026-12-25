#!/usr/bin/env bash
# Use the actual engine from each frozen revision. Only the harness is shared.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
core=third_party/mochizuki/windows/src/core
for key in ${!NR_IL_@}; do unset "$key"; done
export NR_RDX_DIRECT_READBACK=1
# Compile the original engine and each original set of shaders, independently from the candidate.
for build in released tested candidate; do
    root="$tmp/$build"
    mkdir -p "$root"
    if [[ $build != candidate ]]; then
        rev=470134b9f015f512f67a7b077c7961140f268a57
        if [[ $build == tested ]]; then rev=5dba0cd57ce243dc2ac42d4a2297559881c7886e; fi
        git archive "$rev" -- "$core" third_party/mochizuki/windows/shaders/{rdna4/include,renodx,renodx-prep,renodx-fast} \
            tools/build-mochizuki-renodx.py tests/{fast217.cpp,fast217.comp,reno_gpu216_vk.cpp} |
            tar -x -C "$root"
    else
        ln -s "$PWD/third_party" "$root/third_party"
        ln -s "$PWD/tools" "$root/tools"
        ln -s "$PWD/tests" "$root/tests"
    fi
    sed '/^int main(/,$d' tests/sade217.cpp > "$root/stage218.inc"
    if [[ $build == released ]]; then
        # 470134b9 predates the Sade selector and telemetry. There is no Sade case on this executable.
        sed -i -e '/s\.fast_sade = /d' -e 's/stage\.sade_active()/0u/g' "$root/stage218.inc"
    fi
    sed 's/^int main(/int fast217Main(/' "$root/tests/fast217.cpp" > "$root/fast217_fixture.inc"
    "${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$root/$core" \
        -I"$root" -I"$root/tests" -x c++ tests/compare218.inc "$root/$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$root/check"
    if [[ ${1:-} == --compile-only ]]; then continue; fi
    (
        cd "$root"
        python3 -I -B - "$(command -v slangc)" "$(command -v glslangValidator)" <<'PY'
from pathlib import Path
import importlib.util, sys
spec = importlib.util.spec_from_file_location('engine', 'tools/build-mochizuki-renodx.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
build.slangc = lambda _: Path(sys.argv[1])
build.main('third_party/mochizuki', 'spv', 'scratch', sys.argv[2])
PY
        glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o net.spv
        if [[ $build == candidate ]]; then
            # 2.1.19 changes two things of Sade: the history it hands the network, which this stand-in does not read (ghost219.sh does),
            # and what it puts where ground was just uncovered (kRings). Without the second the rest must be what was tested, to the bit.
            fast=third_party/mochizuki/windows/shaders/renodx-fast
            sed 's/^const int kRings = 24;/const int kRings = 0;/' "$fast/il.comp" > il218.comp
            if cmp -s "$fast/il.comp" il218.comp; then echo 'il.comp has no kRings to switch off' >&2; exit 1; fi
            cp -r spv spv218
            glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE "-I$fast" il218.comp -o spv218/renodx_il_sade.spv
            glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DNR_STYLE_GRADE_CLOSED "-I$fast" il218.comp -o spv218/renodx_il_sade_ga.spv
        fi
        for mode in Real Extrapolation Sade; do
            if [[ $build == released && $mode == Sade || $build == tested && $mode != Sade ]]; then continue; fi
            shaders=$root/spv
            if [[ $build == candidate && $mode == Sade ]]; then shaders=$root/spv218; fi
            ./check net.spv "$shaders" "$mode.bin" "$mode"
        done
    )
done
if [[ ${1:-} == --compile-only ]]; then exit 0; fi
for mode in Real Extrapolation Sade; do
    ref=released
    if [[ $mode == Sade ]]; then ref=tested; fi
    test -s "$tmp/$ref/$mode.bin"
    cmp "$tmp/$ref/$mode.bin" "$tmp/candidate/$mode.bin"
    echo "PASS $mode vs $ref: network inputs, restart flags and RGB identical"
    sha256sum "$tmp/candidate/$mode.bin"
done
# Retain the historical three-way quality bounds on the revision that contained V1 and V2.
git archive 5dba0cd57ce243dc2ac42d4a2297559881c7886e -- tests/sade217.sh tests/sade217.cpp | tar -x -C "$tmp/tested"
(cd "$tmp/tested" && bash tests/sade217.sh "$tmp/tested/spv")
