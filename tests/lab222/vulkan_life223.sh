#!/usr/bin/env bash
# From repo root. OUT must be new. Builds locally with the installed shader compiler.
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
test_dir=$(cd "$(dirname "$0")" && pwd)
out=${1:?new working directory}
mkdir "$out"
cd "$out"
export TMPDIR="$PWD" XDG_CACHE_HOME="$PWD/cache" MESA_SHADER_CACHE_DIR="$PWD/cache"
test "$VK_INSTANCE_LAYERS" = VK_LAYER_KHRONOS_validation
test "$VK_LAYER_ENABLES" = VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT
for key in ${!NR_IL_@}; do unset "$key"; done
old=63312fbb6eed0e4ce8f803119dc171c88f5ac9be
candidate=$(git -C "$repo" rev-parse HEAD)
echo "$old" >reference.sha
echo "$candidate" >candidate.sha
sha256sum "$test_dir"/vulkan_life223.{sh,cpp,py} | sed -E 's,[^ ]+/,,' >tools.sha256
core=third_party/mochizuki/windows/src/core
wrap=()
for name in Image ImageView Buffer DescriptorSetLayout PipelineLayout ShaderModule CommandPool Fence DescriptorPool; do
    wrap+=(-Wl,--wrap=vkCreate"$name" -Wl,--wrap=vkDestroy"$name")
done
for name in CreateComputePipelines DestroyPipeline AllocateMemory FreeMemory AllocateDescriptorSets ResetDescriptorPool FreeDescriptorSets; do
    wrap+=(-Wl,--wrap=vk"$name")
done
for arm in reference candidate; do
    mkdir "$arm"
    (
        cd "$arm"
        git -C "$repo" archive "$(cat ../"$arm".sha)" -- tests/{fast217.comp,fast217.cpp,reno_gpu216_vk.cpp} "$core" \
            third_party/mochizuki/windows/shaders/{renodx,renodx-prep,renodx-fast,rdna4/include} \
            tools/build-mochizuki-renodx.py | tar -x
        sed 's/^int main(/int fast217Main(/' tests/fast217.cpp > fast217_fixture.inc
        glslangValidator -V --target-env vulkan1.3 tests/fast217.comp -o net.spv
        python3 -IB - "$(command -v slangc)" "$(command -v glslangValidator)" <<'PY'
from pathlib import Path
import importlib.util, sys
spec = importlib.util.spec_from_file_location('engine', 'tools/build-mochizuki-renodx.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
build.slangc = lambda _: Path(sys.argv[1])
build.main('third_party/mochizuki', 'spv', 'scratch', sys.argv[2])
PY
        "${CXX:-g++}" -std=c++20 -O2 -pthread -I"${LEMMYLEVNI_VULKAN_HEADERS:-/usr/include}" -I"$core" -I. -Itests \
             "$test_dir/vulkan_life223.cpp" "$core/nr_renodx.cpp" "${wrap[@]}" -l:libvulkan.so.1 -o life
        ./life net.spv spv measured.csv frames.rgb 2>&1 | tee runtime.txt
        if grep -Eq 'Validation Error|Validation Warning|SYNC-HAZARD|VUID-|[[:space:]]ERROR[[:space:]]' runtime.txt; then
            echo "Vulkan validation failed for $arm" >&2
            exit 1
        fi
        sha256sum tests/* "$core"/nr_{renodx.cpp,renodx.hpp,gpu_completion.hpp} fast217_fixture.inc \
            spv/*.spv net.spv life measured.csv frames.rgb runtime.txt >identities.sha256
    )
done
cmp reference/frames.rgb candidate/frames.rgb
python3 -IB "$test_dir/vulkan_life223.py" . --capture
