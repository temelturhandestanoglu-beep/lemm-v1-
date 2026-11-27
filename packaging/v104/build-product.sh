#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Usage: $0 <pinned-build-support> <new-output>" >&2
    exit 2
fi

repo=$(cd -- "$(dirname -- "$0")/../.." && pwd)
support=$(realpath -- "$1")
output=$(realpath -m -- "$2")
tool_root="$support/tools"
recipe=packaging/v104/recipe.py
export LEMMYLEVNI_DXC="$tool_root/windows-cross/dxc/bin/dxc"
export PYTHONDONTWRITEBYTECODE=1
export LEMMYLEVNI_SM5_COMPILER="$support/sm5/compiler/compile.exe"
export LEMMYLEVNI_WINDOWS_RUNNER="$support/sm5/assets/wibo-x86_64"
export PATH="$tool_root/pwsh-7.4.6:$PATH"
# LeakSanitizer cannot inspect processes under the workspace ptrace policy.
export ASAN_OPTIONS="${ASAN_OPTIONS:+$ASAN_OPTIONS:}detect_leaks=0"
export LSAN_OPTIONS="${LSAN_OPTIONS:+$LSAN_OPTIONS:}detect_leaks=0"
jobs=${LEMMYLEVNI_CORE_JOBS:-4}
cd -- "$repo"
revision=$(git rev-parse HEAD)

[[ -z $(git status --porcelain=v1 --untracked-files=all) ]]
[[ "$output/" != "$repo/"* && ! -e "$output" && ! -L "$output" ]]
grep -Fxq '#define VER_FORK_VERSION "1.04"' OptiScaler/resource.h
grep -Fxq '#define VER_FORK_RELEASE_BUILD "rc2"' OptiScaler/resource.h
test -x "$support/sm5/compiler/compile.exe"
test -x "$support/sm5/assets/wibo-x86_64"
test -x "$tool_root/glslang-16.5.0/glslang"
test -f "${LEMMYLEVNI_VULKAN_ICD:?Set LEMMYLEVNI_VULKAN_ICD to the installed software Vulkan ICD}"
mkdir -p -- "$output"

run_build() {
    local name=$1
    shift
    printf '%s %s\n' "$name" "$revision"
    python3 -B "$@" >"$output/$name-console.log" 2>&1
}

run_build core packaging/h025/rebuild/build-optiscaler-cross.py \
    --repo "$repo" --tools-root "$tool_root" --out "$output/core" --clean --jobs "$jobs" \
    --shader-compiler "$support/sm5/compiler/compile.exe" \
    --windows-runner "$support/sm5/assets/wibo-x86_64" &
core_pid=$!

run_build cpu "$recipe" cpu --repo "$repo" --out "$output/cpu" &
cpu_pid=$!

build_small_roles() {
    run_build ae-shaders tests/test_ae_shaders104.py \
        --dxc "$LEMMYLEVNI_DXC" --out "$output/ae-shaders" || return
    run_build motion-views tests/test_motion_views103.py \
        --compiler "$LEMMYLEVNI_SM5_COMPILER" --runner "$LEMMYLEVNI_WINDOWS_RUNNER" \
        --dxc "$LEMMYLEVNI_DXC" --icd "$LEMMYLEVNI_VULKAN_ICD" --out "$output/motion-views" || return
    run_build native-debug-shaders tests/test_native_debug_shaders103.py \
        --toolchain "$tool_root/windows-cross" --d3dcompiler "$support/sm5/compiler/d3dcompiler_47.dll" \
        --runner "$LEMMYLEVNI_WINDOWS_RUNNER" --out "$output/native-debug-shaders" || return
    run_build nr packaging/h025/rebuild/build-mochizuki-cross.py \
        --repo "$repo" --tools-root "$tool_root" --out "$output/nr" --clean --jobs 2 \
        --glslang "$tool_root/glslang-16.5.0/glslang" || return
    run_build host tools/build-dx9-host-cross.py \
        --repo "$repo" --toolchain "$tool_root" --out "$output/host" --revision "$revision" || return
    for proxy in dxgi d3d9 opengl32; do
        run_build "$proxy" tools/build-dxgi-proxy-cross.py \
            --repo "$repo" --toolchain "$tool_root" --out "$output/$proxy" --revision "$revision" --kind "$proxy" || return
    done
    run_build daniel-carrier packaging/v236/carrier.py \
        --repo "$repo" --tools-root "$tool_root" --out "$output/daniel-carrier"
}

build_small_roles &
roles_pid=$!

status=0
wait "$core_pid" || status=1
wait "$cpu_pid" || status=1
wait "$roles_pid" || status=1
exit "$status"
