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
if grep -Eq 'Validation Error|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' "$tmp/log"; then
    echo 'Vulkan validation reported errors' >&2
    exit 1
fi
