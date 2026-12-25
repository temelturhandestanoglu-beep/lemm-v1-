#!/usr/bin/env bash
# Linux with the Vulkan headers from tests/ci_vulkan218.sh. No GPU or weights required.
set -euo pipefail
cd "$(dirname "$0")/.."
core=third_party/mochizuki/windows/src/core
records=${1:-third_party/mochizuki/windows/data/aco/rdna4/records}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
"${CXX:-g++}" -std=c++20 -O0 -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" \
    tests/mochi_core219.cpp "$core/nr_native_plan.cpp" -o "$tmp/core"
"$tmp/core" "$records"
