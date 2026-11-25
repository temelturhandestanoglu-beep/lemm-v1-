#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 8 ]]; then
    echo "Usage: $0 <build> <new-output> <2.3.1-zip> <2.3.1-tree> <2.3.8.2-nr-tree> <official-nvidia-dir> <pwsh> <verified-neuralhub-host-fixture>" >&2
    exit 2
fi

repo=$(cd -- "$(dirname -- "$0")/../.." && pwd)
build=$(realpath -- "$1")
output=$(realpath -m -- "$2")
base_zip=$(realpath -- "$3")
base=$(realpath -- "$4")
previous=$(realpath -- "$5")
official=$(realpath -- "$6")
pwsh=$(realpath -- "$7")
verified_host=$(realpath -- "$8")
recipe=packaging/v2383/recipe.py
standard="$output/standard/Lemmylevni-2.3.8.3-final"
package="$output/Lemmylevni-2.3.8.3-NR-Dahil"
export PYTHONDONTWRITEBYTECODE=1
cd -- "$repo"

[[ -z $(git status --porcelain=v1 --untracked-files=all) ]]
for input in "$repo" "$build" "$base" "$previous" "$official"; do
    [[ "$output/" != "$input/"* ]]
done
[[ ! -e "$output" && ! -L "$output" ]]
mkdir -p -- "$output/standard"

run_step() {
    local name=$1
    shift
    printf '%s\n' "$name"
    python3 -B "$recipe" "$@" >"$output/$name.log" 2>&1
}

run_step standard-assemble build --base-zip "$base_zip" --core "$build/core" \
    --nr-runtime-build "$build/nr" --host-build "$build/host" --dxgi-proxy-build "$build/dxgi" \
    --d3d9-proxy-build "$build/d3d9" --opengl32-proxy-build "$build/opengl32" \
    --carrier-build "$build/daniel-carrier" --tests "$build/cpu/results.json" --out "$standard"
run_step nr-assemble assemble --standard "$standard" --official-dir "$official" --out "$package"

"$pwsh" -NoProfile -NonInteractive -File packaging/v238/test_int4_arguments.ps1 "$package" \
    >"$output/int4-arguments.json"

run_step matrix matrix --standard "$standard" --package "$package" --base "$base" \
    --pwsh "$pwsh" --verified-host-fixture "$verified_host" --out "$output/installer-evidence" --jobs 1

run_lifecycle() {
    local architecture=$1
    run_step "$architecture" lifecycle --standard "$standard" --package "$package" --previous "$previous" \
        --pwsh "$pwsh" --verified-host-fixture "$verified_host" --out "$output/$architecture-evidence" --arch "$architecture"
}

run_lifecycle x64
run_lifecycle x86

run_step finalize finalize --standard "$standard" --package "$package" \
    --installer-evidence "$output/installer-evidence" --x64-evidence "$output/x64-evidence" \
    --x86-evidence "$output/x86-evidence" --out "$output/delivery"
