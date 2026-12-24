#!/usr/bin/env bash
# Sourced by both Linux software Vulkan jobs, using identical compiler and validation settings.
set -euo pipefail
test -n "$RUNNER_TEMP"
d="$RUNNER_TEMP/vulkan-headers"
git init -q "$d"
git -C "$d" fetch -q --depth 1 https://github.com/KhronosGroup/Vulkan-Headers.git 69adb3b9f65bd88e3b1794dc04dd3a9de660f13b
git -C "$d" checkout -q FETCH_HEAD
test "$(git -C "$d" rev-parse HEAD)" = 69adb3b9f65bd88e3b1794dc04dd3a9de660f13b
export LEMMYLEVNI_VULKAN_HEADERS="$d/include"
echo "LEMMYLEVNI_VULKAN_HEADERS=$d/include" >> "$GITHUB_ENV"
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends mesa-vulkan-drivers libvulkan1 glslang-tools vulkan-validationlayers
sdk="$RUNNER_TEMP/slang216"
mkdir -p "$sdk"
curl -fsSL --retry 3 -o "$sdk/slang.tar.gz" https://github.com/shader-slang/slang/releases/download/v2026.19/slang-2026.19-linux-x86_64-glibc-2.28.tar.gz
echo "bd7afcb0956dee9304f44ed115e9aaa7140704271b5c3294bcb237e3ae67adc7  $sdk/slang.tar.gz" | sha256sum -c -
tar -xzf "$sdk/slang.tar.gz" -C "$sdk"
compiler=$(find "$sdk" -name slangc -type f -print -quit)
test -x "$compiler"
bin=$(dirname "$compiler")
export PATH="$bin:$PATH" LD_LIBRARY_PATH="$bin/../lib:$bin:${LD_LIBRARY_PATH:-}"
export VK_DRIVER_FILES=$(find /usr/share/vulkan/icd.d/ -name 'lvp*.json' -print -quit)
test -f "$VK_DRIVER_FILES"
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
export VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
