#!/usr/bin/env bash
# Run from the checkout root on Linux. Use the SDK compiler on PATH and a separate scratch directory.
# Dependencies: Vulkan-Headers, loader, Slang 2026.19, glslangValidator, C++20, Python 3.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export NR_RDX_DIRECT_READBACK=1 NR_RDX_SDR_INPLACE=1
compiler=$(command -v slangc)
glslang=$(command -v glslangValidator)
python3 -B - "$tmp" "$compiler" "$glslang" <<'PY'
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import sys

out = Path(sys.argv[1])
spec = spec_from_file_location('renodx_build', 'tools/build-mochizuki-renodx.py')
build = module_from_spec(spec)
spec.loader.exec_module(build)
# Only replace the Windows-specific tool locator. Compile the same files with the same flags.
build.slangc = lambda upstream: Path(sys.argv[2])
build.main('third_party/mochizuki', out / 'spv', out / 'scratch', sys.argv[3])
PY
core=third_party/mochizuki/windows/src/core
"${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" \
    tests/reno_gpu216_vk.cpp "$core/nr_renodx.cpp" -l:libvulkan.so.1 -o "$tmp/compare"
"$tmp/compare" "$tmp/spv" "$@"
# Use the same shader set for the five fast methods and the old IL shader from this branch.
bash tests/fast217.sh "$tmp/spv" --prior-auto
# 2.1.17 Sade test: same network input as the shared pair, no history across a method switch, missing files.
bash tests/sade217.sh "$tmp/spv"
