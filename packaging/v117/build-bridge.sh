#!/usr/bin/env bash
# Build the three 32-bit graphics proxies and their 64-bit companion from one revision.
set -euo pipefail
if [[ $# != 2 ]]; then
    echo "Usage: bash build-bridge.sh TOOLCHAIN NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi

repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
revision=$(git -C "$repo" rev-parse HEAD)
toolchain=$(realpath -e -- "$1")
output=$(realpath -m -- "$2")
if [[ -e "$output" || -L "$output" || "$output" == "$repo" || "$output" == "$repo/"* ]]; then
    echo "Choose a new output directory outside the source tree." >&2
    exit 2
fi

stage=$(mktemp -d -- "$(dirname "$output")/.bridge-build.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
args=(--repo "$repo" --toolchain "$toolchain" --revision "$revision")
for proxy in dxgi d3d9 opengl32; do
    python3 "$repo/tools/build-dxgi-proxy-cross.py" "${args[@]}" --kind "$proxy" --out "$stage/$proxy"
done
python3 "$repo/tools/build-dx9-host-cross.py" "${args[@]}" --out "$stage/host"
(
    cd "$stage"
    sha256sum dxgi/dxgi.dll d3d9/d3d9.dll opengl32/opengl32.dll host/OptiScalerDx9Host.exe > SHA256SUMS
)
mv -Tn -- "$stage" "$output"
[[ ! -d "$stage" ]]
