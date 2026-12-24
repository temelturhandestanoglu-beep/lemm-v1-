#!/usr/bin/env bash
# Linux, from the repository root: the SDR black-level restore of this checkout against the one tested in 5dba0cd5.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
core=third_party/mochizuki/windows/src/core
old=5dba0cd57ce243dc2ac42d4a2297559881c7886e
for key in ${!NR_IL_@}; do unset "$key"; done
glslangValidator -V --target-env vulkan1.3 tests/dark219.comp -o "$tmp/net.spv"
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
        tests/dark219.cpp "$root/$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$root/dark219"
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
# The frame decoded where it lies, and into an image of its own: both routes, one after the other.
for place in 1 0; do
    export NR_RDX_SDR_INPLACE=$place
    "$tmp/before/dark219" "$tmp/net.spv" "$tmp/before/spv" "$tmp/before-$place.bin" expect-red 2>&1 | tee -a "$tmp/log"
    "$tmp/now/dark219" "$tmp/net.spv" "$tmp/now/spv" "$tmp/now-$place.bin" check 2>&1 | tee -a "$tmp/log"
    cmp "$tmp/before-$place.bin" "$tmp/now-$place.bin"
    echo "PASS in place=$place: Off, Every block and Smooth draw what they drew"
done
cmp "$tmp/now-1.bin" "$tmp/now-0.bin"
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
