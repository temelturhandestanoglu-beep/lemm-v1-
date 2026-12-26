"""CPU fault injection. Compile the real bridge Image and ProductRuntime with Vulkan headers.
No driver, neural work, frame processing or timing. A live network must survive failed replacements.
"""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
core = root / 'third_party/mochizuki/windows/src/core'
src = (root / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text(encoding='utf-8')


def cut(start, stop):
    i = src.index(start)
    return src[i:src.index(stop, i)]


test = r"""
#include "nr_renodx.hpp"
#include <cassert>
#include <cstdio>
#include <map>
#include <set>
#include <stdexcept>

using HRESULT = long;
using UINT = unsigned;
constexpr HRESULT S_OK = 0;
@errors@
@check@
struct Vulkan {
    VkDevice device = reinterpret_cast<VkDevice>(47);
    VkQueue queue {};
    VkPhysicalDeviceMemoryProperties memory {};
    @memory@
};

// Count all successful handles. Failed output parameters are deliberately unusable.
static Vulkan vk;
static uintptr_t serial = 100;
static int fail, step, activeStages, activeNetworks;
static bool canExport = true;
static VkResult error;
static std::set<VkImage> images;
static std::map<VkDeviceMemory,VkImage> allocations;
static std::map<VkImageView,VkImage> views;
static VkImage pending;

namespace nr {
namespace frame_reuse { class Stage; }
struct Runtime::Impl {};
Runtime::Runtime(const HostDevice&, const RuntimeConfig&, const ControlMaskConfig&, const TemporalConfig&) {
    ++activeNetworks;
}
Runtime::~Runtime() { --activeNetworks; }
namespace renodx {
struct Stage::Impl {};
Stage::Stage(const HostDevice&, const StageConfig&) { ++activeStages; }
Stage::~Stage() { --activeStages; }
bool Stage::exports_first() const {
    if (fail == 9) throw std::bad_alloc();
    return canExport;
}
}
}

VkResult vkCreateImage(VkDevice d, const VkImageCreateInfo* c, const VkAllocationCallbacks*, VkImage* out) {
    assert(d == vk.device && c->extent.width && c->extent.height);
    if (++step == fail) { *out = reinterpret_cast<VkImage>(1); return error; }
    pending = *out = reinterpret_cast<VkImage>(++serial);
    assert(images.insert(*out).second);
    return VK_SUCCESS;
}
void vkGetImageMemoryRequirements(VkDevice d, VkImage image, VkMemoryRequirements* req) {
    assert(d == vk.device && image == pending);
    *req = {4096, 256, ++step == fail ? 0u : 1u};
}
VkResult vkAllocateMemory(VkDevice d, const VkMemoryAllocateInfo* ai, const VkAllocationCallbacks*, VkDeviceMemory* out) {
    assert(d == vk.device && ai->memoryTypeIndex == 0 && ai->allocationSize == 4096);
    if (++step == fail) { *out = reinterpret_cast<VkDeviceMemory>(1); return error; }
    *out = reinterpret_cast<VkDeviceMemory>(++serial);
    assert(allocations.emplace(*out, pending).second);
    return VK_SUCCESS;
}
VkResult vkBindImageMemory(VkDevice d, VkImage i, VkDeviceMemory m, VkDeviceSize offset) {
    assert(d == vk.device && !offset && images.count(i) && allocations.at(m) == i);
    return ++step == fail ? error : VK_SUCCESS;
}
VkResult vkCreateImageView(VkDevice d, const VkImageViewCreateInfo* ci, const VkAllocationCallbacks*, VkImageView* out) {
    assert(d == vk.device && images.count(ci->image));
    *out = reinterpret_cast<VkImageView>(++serial);
    assert(views.emplace(*out, ci->image).second);
    return VK_SUCCESS;
}
void vkDestroyImageView(VkDevice d, VkImageView view, const VkAllocationCallbacks*) {
    assert(d == vk.device && views.erase(view) == 1);
}
void vkDestroyImage(VkDevice d, VkImage image, const VkAllocationCallbacks*) {
    assert(d == vk.device && images.erase(image) == 1);
    for (auto [view, src] : views) assert(src != image);
}
void vkFreeMemory(VkDevice d, VkDeviceMemory m, const VkAllocationCallbacks*) {
    assert(d == vk.device && !images.count(allocations.at(m)) && allocations.erase(m) == 1);
}

@image@
@key@
struct ReuseOrigins {};
@product@

static nr::HostDevice host;
static NetworkKey key;
static std::unique_ptr<ProductRuntime> build(int fault = 0) {
    fail = fault;
    step = 0;
    return std::make_unique<ProductRuntime>(host, nr::RuntimeConfig{}, nr::TemporalConfig{}, key, vk);
}
static void check(const Image& i, VkFormat f) {
    assert(images.count(i.image) && allocations.at(i.memory) == i.image && i.sampled.format == f);
}

int main() {
    host.device = vk.device;
    vk.memory.memoryTypeCount = 1;
    vk.memory.memoryTypes[0].propertyFlags = VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
    key.width = key.renoWidth = 2560;
    key.height = key.renoHeight = 1440;
    key.format = VK_FORMAT_B8G8R8A8_UNORM;
    { auto plain = build(); assert(!plain->reno && !step); }
    key.renodx = true;
    { auto one = build(); assert(step == 4 && !one->first.image); }
    key.firstPass = true;
    canExport = false;
    { auto limited = build(); assert(step == 4 && !limited->first.image); }
    canExport = true;
    assert(!activeStages && !activeNetworks && images.empty() && allocations.empty());

    auto live = build();
    assert(step == 8);
    nr::ColourFrame frame {};
    frame.image = live->exposure.image;
    frame.format = VK_FORMAT_R32_SFLOAT;
    frame.usage = VK_IMAGE_USAGE_SAMPLED_BIT;
    const auto view = live->exposure.Sampled(vk.device, frame);
    assert(view.view && views.size() == 1);
    unsigned failures = 0, leaks = 0;
    for (int cycle = 0; cycle < 100; ++cycle) {
        for (auto kind : {VK_ERROR_OUT_OF_DEVICE_MEMORY, VK_ERROR_OUT_OF_HOST_MEMORY, VK_ERROR_DEVICE_LOST}) {
            error = kind;
            for (int fault = 1; fault <= 9; ++fault) {
                const auto oldImages = images;
                const auto oldMemory = allocations;
                try { build(fault); assert(false); }
                catch (const NrError& e) {
                    assert(step == fault && e.kind == KindOf(kind) && e.vk == kind);
                }
                catch (const std::bad_alloc&) { assert(fault == 9); }
                catch (const std::runtime_error& e) {
                    assert((fault == 2 || fault == 6) && std::string(e.what()) == "no memory type for an image or buffer");
                }
                ++failures;
                assert(activeNetworks == 1 && activeStages == 1);
                check(live->exposure, VK_FORMAT_R32_SFLOAT);
                check(live->first, VK_FORMAT_R32G32B32A32_SFLOAT);
                assert(views.size() == 1 && views.at(view.view) == live->exposure.image);
                if (images != oldImages || allocations != oldMemory) {
                    if (cycle == 0 && kind == VK_ERROR_OUT_OF_DEVICE_MEMORY)
                        std::printf("fault %d leaked images %zu, memory %zu\n", fault,
                                    images.size() - oldImages.size(), allocations.size() - oldMemory.size());
                    ++leaks;
                    // Reset only the simulated ledger so the next injection is independent.
                    images = oldImages;
                    allocations = oldMemory;
                }
            }
        }
        auto replacement = build();
        check(replacement->exposure, VK_FORMAT_R32_SFLOAT);
        check(replacement->first, VK_FORMAT_R32G32B32A32_SFLOAT);
        assert(images.size() == 4 && allocations.size() == 4);
    }
    live.reset();
    assert(images.empty() && allocations.empty() && views.empty() && !activeStages && !activeNetworks);
    std::printf("vram220: %u/%u failed constructions leaked, 100 successful replacements, 3 controls\n", leaks, failures);
    return leaks || failures != 2700;
}
"""
for token, start, stop in [
    ('@errors@', 'struct NrError :', 'NrError::Kind KindOf(HRESULT'),
    ('@check@', 'void VkCheck(', '// This process'),
    ('@memory@', 'uint32_t MemoryType(', '    void Destroy()'),
    ('@image@', 'constexpr VkImageUsageFlags kImageUsage', 'void ImageBarrier'),
    ('@key@', 'struct NetworkKey\n', '// Track the actual inputs'),
    ('@product@', 'struct ProductRuntime :', '// Super Resolution'),
]:
    test = test.replace(token, cut(start, stop))

with tempfile.TemporaryDirectory() as td:
    exe = Path(td) / 'vram220'
    flags = ['-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-Wno-missing-field-initializers',
             '-fno-sanitize-recover=all', '-fsanitize=address,undefined', '-no-pie', '-I', core]
    if headers := os.environ.get('LEMMYLEVNI_VULKAN_HEADERS'):
        flags += ['-I', headers]
    subprocess.run(['g++', *flags, '-x', 'c++', '-', '-o', exe], input=test, text=True, check=True)
    subprocess.run([exe], check=True)
