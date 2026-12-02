#!/usr/bin/env bash
# Build the embedded OpenSR provider without the ASI or validation executable.
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "Usage: bash build-opensr.sh TOOLCHAIN NEW_OUTPUT_DIRECTORY GLSLANG_VALIDATOR" >&2
    exit 2
fi
repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
toolchain=$(realpath -e "$1")
output=$(realpath -m "$2")
glslang=$(realpath -e "$3")
revision=98725cc4875fa8800097b0e87899f10487c4af0c
cross="$toolchain/windows-cross"
sdk="$cross/msvc"
llvm="$cross/usr/lib/llvm-20/bin"
[[ ! -e "$output" && "$output" != "$repo" && "$output" != "$repo/"* ]]
build=$(mktemp -d "$(dirname "$output")/.opensr-build.XXXXXXXX")
trap 'rm -rf -- "$build"' EXIT

if ! git -C "$repo" cat-file -e "$revision^{commit}" 2>/dev/null; then
    git -C "$repo" fetch --no-tags --depth=1 https://github.com/OpenNeuralRendering/OpenSR.git "$revision"
fi
mkdir "$build/source" "$build/bin"
git -C "$repo" archive "$revision" runtime gpu/shaders LICENSE THIRD_PARTY.md | tar -x -C "$build/source"
ln -s "$llvm/clang" "$build/bin/clang-cl"
export LD_LIBRARY_PATH="$cross/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

cat >"$build/toolchain.cmake" <<EOF
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_CXX_COMPILER "$build/bin/clang-cl")
set(CMAKE_CXX_COMPILER_TARGET x86_64-pc-windows-msvc)
set(CMAKE_CXX_FLAGS_INIT "/imsvc$sdk/crt/include /imsvc$sdk/sdk/include/ucrt /imsvc$sdk/sdk/include/um /imsvc$sdk/sdk/include/shared /imsvc$sdk/sdk/include/winrt")
set(CMAKE_LINKER "$llvm/lld-link")
set(CMAKE_AR "$llvm/llvm-lib")
set(CMAKE_MT "$llvm/llvm-mt")
set(CMAKE_RC_COMPILER "$llvm/llvm-rc")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "/LIBPATH:$sdk/crt/lib/x86_64 /LIBPATH:$sdk/sdk/lib/um/x86_64 /LIBPATH:$sdk/sdk/lib/ucrt/x86_64")
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
EOF

cmake -S "$build/source/runtime" -B "$build/obj" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$build/toolchain.cmake" \
    -DVulkan_INCLUDE_DIR="$repo/external/vulkan/include" \
    -DVulkan_LIBRARY="$repo/OptiScaler/library/vulkan/vulkan-1.lib" \
    -DGLSLANG="$glslang" -DDXC="$cross/dxc/bin/dxc" -DOSR_ASI=OFF
cmake --build "$build/obj" --target OpenSrRuntime
stage="$build/obj/stage"
cp "$build/source/LICENSE" "$stage/opensr/LICENSE.txt"
cp "$build/source/THIRD_PARTY.md" "$stage/opensr/THIRD_PARTY.md"
cp "$build/source/runtime/THIRD_PARTY.md" "$stage/opensr/RUNTIME-THIRD-PARTY.md"
printf '%s\n' "https://github.com/OpenNeuralRendering/OpenSR/tree/$revision" >"$stage/opensr/SOURCE.txt"
mv -Tn -- "$stage" "$output"
[[ ! -d "$stage" ]]
