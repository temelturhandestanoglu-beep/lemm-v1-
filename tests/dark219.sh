#!/usr/bin/env bash
# Linux, from the repository root: near-black of this checkout against what was tested in 5dba0cd5 - the SDR black-level
# restore's Auto, and Extrapolation's own black.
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
# Extrapolation's black (st_shown) is looked at apart, below: for the restore both engines draw it the new way.
cp -r "$tmp/before/spv" "$tmp/before/spv-own"
for part in prep apply; do
    if cmp -s "$tmp/before/spv/renodx_st_$part.spv" "$tmp/now/spv/renodx_st_$part.spv"; then
        echo "renodx_st_$part.spv did not change" >&2
        exit 1
    fi
    cp "$tmp/now/spv/renodx_st_$part.spv" "$tmp/before/spv/"
done
# Sade hands the network another history since 2.1.19, so its pictures are not compared here. The restore is the same programs
# for every method: none but the reviewed ones may differ.
for file in "$tmp"/before/spv-own/*.spv; do
    case ${file##*/} in
        renodx_st_prep.spv | renodx_st_apply.spv | renodx_il_sade*.spv) ;;
        *) cmp "$file" "$tmp/now/spv/${file##*/}" ;;
    esac
done
# The frame decoded where it lies, and into an image of its own: both routes, one after the other.
for place in 1 0; do
    export NR_RDX_SDR_INPLACE=$place
    "$tmp/before/dark219" "$tmp/net.spv" "$tmp/before/spv" "$tmp/before-$place.bin" expect-red 2>&1 | tee -a "$tmp/log-before"
    "$tmp/now/dark219" "$tmp/net.spv" "$tmp/now/spv" "$tmp/now-$place.bin" check 2>&1 | tee -a "$tmp/log"
    cmp "$tmp/before-$place.bin" "$tmp/now-$place.bin"
    echo "PASS in place=$place: Off, Every block and Smooth draw what they drew"
done
cmp "$tmp/now-1.bin" "$tmp/now-0.bin"
cp -r "$tmp/now/spv" "$tmp/now/spv-older"
rm "$tmp"/now/spv-older/renodx_legacy_dark_{reduce,decode}.spv
"$tmp/now/dark219" "$tmp/net.spv" "$tmp/now/spv-older" "$tmp/missing.bin" missing 2>&1 | tee -a "$tmp/log"
grep -q 'the black-level restore by the pixel is unavailable' "$tmp/log"
echo "PASS a shader folder without Auto's files"
"$tmp/before/dark219" "$tmp/net.spv" "$tmp/before/spv-own" "$tmp/black-before.bin" black-red 2>&1 | tee -a "$tmp/log-before"
"$tmp/now/dark219" "$tmp/net.spv" "$tmp/now/spv" "$tmp/black-now.bin" black 2>&1 | tee -a "$tmp/log"
test -s "$tmp/black-now.bin"
cmp "$tmp/black-before.bin" "$tmp/black-now.bin"
echo "PASS Extrapolation: black stays under the dark around it, and away from it nothing changed"
# This checkout's engine alone. The older one binds a colour image to the look's integer history where Detail stability is off
# (VUID-vkCmdDispatch-format-07753); nothing else may be wrong with it, or the comparison above is worth nothing.
if grep -E 'VUID-|SYNC-HAZARD' "$tmp/log-before" | grep -Fqv 'VUID-vkCmdDispatch-format-07753'; then
    echo 'the older engine raises other Vulkan validation errors too' >&2
    exit 1
fi
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
