#!/usr/bin/env bash
# Linux, from the repository root: the history Sade hands the network, this checkout's engine against 2.1.18's (4f4caf75).
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
core=third_party/mochizuki/windows/src/core
old=4f4caf75cc7c102290cd331e74d5c32c5a9f095f
for key in ${!NR_IL_@}; do unset "$key"; done
glslangValidator -V --target-env vulkan1.3 tests/ghost219.comp -o "$tmp/net.spv"
sed -e 's/^constexpr unsigned W = 128, H = 72,/constexpr unsigned W = 384, H = 216,/' \
    -e 's/W==128 \&\& H==72/W==384 \&\& H==216/' -e 's/^int main(/int fast217Main(/' tests/fast217.cpp > "$tmp/fast217_fixture.inc"
grep -q '^constexpr unsigned W = 384, H = 216,' "$tmp/fast217_fixture.inc"
for build in before now; do
    root="$tmp/$build"
    mkdir -p "$root"
    if [[ $build == before ]]; then
        git archive "$old" -- "$core" third_party/mochizuki/windows/shaders/{rdna4/include,renodx,renodx-prep,renodx-fast} \
            tools/build-mochizuki-renodx.py | tar -x -C "$root"
    else
        ln -s "$PWD/third_party" "$root/third_party"
        ln -s "$PWD/tools" "$root/tools"
    fi
    "${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$root/$core" -I"$tmp" -Itests \
        tests/ghost219.cpp "$root/$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$root/ghost219"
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
    )
done
"$tmp/before/ghost219" "$tmp/net.spv" "$tmp/before/spv" "$tmp/before.bin" expect-red
"$tmp/now/ghost219" "$tmp/net.spv" "$tmp/now/spv" "$tmp/now.bin" check 2>&1 | tee "$tmp/log"
"$tmp/now/ghost219" "$tmp/before.bin" "$tmp/now.bin" compare
"$tmp/now/ghost219" "$tmp/net.spv" "$tmp/now/spv" - mosaic 2>&1 | tee -a "$tmp/log"
# The same engine, but the option asks nothing of the surroundings (as it was at 2ea14203): the mosaic must show it.
fast=third_party/mochizuki/windows/shaders/renodx-fast
cp -r "$tmp/now/spv" "$tmp/open"
sed 's/^    return smoothstep(0\.55, 0\.7, n\.x \/ max(n\.y, 1e-3));$/    return 1.0;/' "$fast/il.comp" > "$tmp/il.comp"
if cmp -s "$fast/il.comp" "$tmp/il.comp"; then echo 'The control changed nothing' >&2; exit 1; fi
glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DLEMMY_SADE_GHOST -I"$fast" "$tmp/il.comp" -o "$tmp/open/renodx_il_sade_ghost.spv"
glslangValidator -V --target-env vulkan1.3 -DLEMMY_SADE -DLEMMY_SADE_GHOST -DNR_STYLE_GRADE_CLOSED -I"$fast" "$tmp/il.comp" -o "$tmp/open/renodx_il_sade_ghost_ga.spv"
if "$tmp/now/ghost219" "$tmp/net.spv" "$tmp/open" - mosaic; then echo 'Without the measure of what lies around the mosaic must fail' >&2; exit 1; fi
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
