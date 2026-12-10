// A Vulkan "driver" that does nothing on a GPU: every object is a fresh handle, every call succeeds, and command
// buffers only remember which secondaries they execute (vkCmdExecuteCommands). It lets the real Frame Reuse stage
// (third_party/mochizuki/windows/src/core/nr_frame_reuse.cpp) run its CPU side - its schedule, its restarts, what
// it tells the network - without a GPU. Nothing drawn here means anything; only the calls' order does.
#include "vk_stub.h"

#include <atomic>
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <map>
#include <mutex>
#include <vector>

namespace vkstub {
std::map<VkCommandBuffer, std::vector<Event>>& events()
{
    static std::map<VkCommandBuffer, std::vector<Event>> e;
    return e;
}
} // namespace vkstub

namespace {
std::atomic<uint64_t> g_next { 0x1000 };
template <class T> T fresh() { return reinterpret_cast<T>(uintptr_t(g_next.fetch_add(0x10))); }
// Sets every VkBool32 after a feature struct's sType / pNext to true.
template <class T> void all_true(T* s)
{
    auto* w = reinterpret_cast<VkBool32*>(reinterpret_cast<char*>(s) + offsetof(T, pNext) + sizeof(void*));
    auto* end = reinterpret_cast<VkBool32*>(reinterpret_cast<char*>(s) + sizeof(T));
    for (; w < end; ++w)
        *w = VK_TRUE;
}
} // namespace

extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateCommandBuffers(VkDevice, const VkCommandBufferAllocateInfo* info,
                                                        VkCommandBuffer* out)
{
    for (uint32_t i = 0; i < info->commandBufferCount; ++i)
    {
        out[i] = fresh<VkCommandBuffer>();
        vkstub::events()[out[i]].clear();
    }
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateDescriptorSets(VkDevice, const VkDescriptorSetAllocateInfo* info,
                                                        VkDescriptorSet* out)
{
    for (uint32_t i = 0; i < info->descriptorSetCount; ++i)
        out[i] = fresh<VkDescriptorSet>();
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateMemory(VkDevice, const VkMemoryAllocateInfo*, const VkAllocationCallbacks*,
                                                VkDeviceMemory* out)
{
    *out = fresh<VkDeviceMemory>();
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkBeginCommandBuffer(VkCommandBuffer cb, const VkCommandBufferBeginInfo*)
{
    vkstub::events()[cb].clear();
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkResetCommandBuffer(VkCommandBuffer cb, VkCommandBufferResetFlags)
{
    vkstub::events()[cb].clear();
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkEndCommandBuffer(VkCommandBuffer) { return VK_SUCCESS; }
VKAPI_ATTR void VKAPI_CALL vkCmdExecuteCommands(VkCommandBuffer cb, uint32_t n, const VkCommandBuffer* secondaries)
{
    // The secondary's content as it is now: a valid application does not re-record it before this list has run, so
    // what the primary runs is fixed here (the stub cannot tell when a submission finishes).
    for (uint32_t i = 0; i < n; ++i)
    {
        const auto content = vkstub::events()[secondaries[i]];
        auto& mine = vkstub::events()[cb];
        mine.insert(mine.end(), content.begin(), content.end());
    }
}
VKAPI_ATTR VkResult VKAPI_CALL vkBindImageMemory(VkDevice, VkImage, VkDeviceMemory, VkDeviceSize) { return VK_SUCCESS; }
VKAPI_ATTR void VKAPI_CALL vkCmdBindDescriptorSets(VkCommandBuffer, VkPipelineBindPoint, VkPipelineLayout, uint32_t,
                                                   uint32_t, const VkDescriptorSet*, uint32_t, const uint32_t*)
{
}
VKAPI_ATTR void VKAPI_CALL vkCmdBindPipeline(VkCommandBuffer, VkPipelineBindPoint, VkPipeline) {}
VKAPI_ATTR void VKAPI_CALL vkCmdBlitImage(VkCommandBuffer, VkImage, VkImageLayout, VkImage, VkImageLayout, uint32_t,
                                          const VkImageBlit*, VkFilter)
{
}
VKAPI_ATTR void VKAPI_CALL vkCmdClearColorImage(VkCommandBuffer, VkImage, VkImageLayout, const VkClearColorValue*,
                                                uint32_t, const VkImageSubresourceRange*)
{
}
VKAPI_ATTR void VKAPI_CALL vkCmdCopyImage(VkCommandBuffer, VkImage, VkImageLayout, VkImage, VkImageLayout, uint32_t,
                                          const VkImageCopy*)
{
}
VKAPI_ATTR void VKAPI_CALL vkCmdDispatch(VkCommandBuffer, uint32_t, uint32_t, uint32_t) {}
VKAPI_ATTR void VKAPI_CALL vkCmdPipelineBarrier(VkCommandBuffer, VkPipelineStageFlags, VkPipelineStageFlags,
                                                VkDependencyFlags, uint32_t, const VkMemoryBarrier*, uint32_t,
                                                const VkBufferMemoryBarrier*, uint32_t, const VkImageMemoryBarrier*)
{
}
VKAPI_ATTR void VKAPI_CALL vkCmdPushConstants(VkCommandBuffer, VkPipelineLayout, VkShaderStageFlags, uint32_t, uint32_t,
                                              const void*)
{
}
VKAPI_ATTR void VKAPI_CALL vkCmdResetQueryPool(VkCommandBuffer, VkQueryPool, uint32_t, uint32_t) {}
VKAPI_ATTR void VKAPI_CALL vkCmdWriteTimestamp(VkCommandBuffer, VkPipelineStageFlagBits, VkQueryPool, uint32_t) {}

#define VKSTUB_CREATE(Fn, Info, Handle)                                                                                \
    VKAPI_ATTR VkResult VKAPI_CALL Fn(VkDevice, const Info*, const VkAllocationCallbacks*, Handle* out)                \
    {                                                                                                                  \
        *out = fresh<Handle>();                                                                                        \
        return VK_SUCCESS;                                                                                             \
    }
VKSTUB_CREATE(vkCreateCommandPool, VkCommandPoolCreateInfo, VkCommandPool)
VKSTUB_CREATE(vkCreateDescriptorPool, VkDescriptorPoolCreateInfo, VkDescriptorPool)
VKSTUB_CREATE(vkCreateDescriptorSetLayout, VkDescriptorSetLayoutCreateInfo, VkDescriptorSetLayout)
VKSTUB_CREATE(vkCreateFence, VkFenceCreateInfo, VkFence)
VKSTUB_CREATE(vkCreateImage, VkImageCreateInfo, VkImage)
VKSTUB_CREATE(vkCreateImageView, VkImageViewCreateInfo, VkImageView)
VKSTUB_CREATE(vkCreatePipelineLayout, VkPipelineLayoutCreateInfo, VkPipelineLayout)
VKSTUB_CREATE(vkCreateQueryPool, VkQueryPoolCreateInfo, VkQueryPool)
VKSTUB_CREATE(vkCreateSampler, VkSamplerCreateInfo, VkSampler)
VKSTUB_CREATE(vkCreateShaderModule, VkShaderModuleCreateInfo, VkShaderModule)
#undef VKSTUB_CREATE

VKAPI_ATTR VkResult VKAPI_CALL vkCreateComputePipelines(VkDevice, VkPipelineCache, uint32_t n,
                                                        const VkComputePipelineCreateInfo*,
                                                        const VkAllocationCallbacks*, VkPipeline* out)
{
    for (uint32_t i = 0; i < n; ++i)
        out[i] = fresh<VkPipeline>();
    return VK_SUCCESS;
}

#define VKSTUB_DESTROY(Fn, Handle)                                                                                     \
    VKAPI_ATTR void VKAPI_CALL Fn(VkDevice, Handle, const VkAllocationCallbacks*) {}
VKSTUB_DESTROY(vkDestroyCommandPool, VkCommandPool)
VKSTUB_DESTROY(vkDestroyDescriptorPool, VkDescriptorPool)
VKSTUB_DESTROY(vkDestroyDescriptorSetLayout, VkDescriptorSetLayout)
VKSTUB_DESTROY(vkDestroyFence, VkFence)
VKSTUB_DESTROY(vkDestroyImage, VkImage)
VKSTUB_DESTROY(vkDestroyImageView, VkImageView)
VKSTUB_DESTROY(vkDestroyPipeline, VkPipeline)
VKSTUB_DESTROY(vkDestroyPipelineLayout, VkPipelineLayout)
VKSTUB_DESTROY(vkDestroyQueryPool, VkQueryPool)
VKSTUB_DESTROY(vkDestroySampler, VkSampler)
VKSTUB_DESTROY(vkDestroyShaderModule, VkShaderModule)
#undef VKSTUB_DESTROY
VKAPI_ATTR void VKAPI_CALL vkFreeMemory(VkDevice, VkDeviceMemory, const VkAllocationCallbacks*) {}

VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice, const char*) { return nullptr; }
VKAPI_ATTR void VKAPI_CALL vkGetImageMemoryRequirements(VkDevice, VkImage, VkMemoryRequirements* r)
{
    r->size = 1 << 20;
    r->alignment = 256;
    r->memoryTypeBits = 1;
}


VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceFeatures2(VkPhysicalDevice, VkPhysicalDeviceFeatures2* f)
{
    auto* b = reinterpret_cast<VkBool32*>(&f->features);
    for (size_t i = 0; i < sizeof(f->features) / sizeof(VkBool32); ++i)
        b[i] = VK_TRUE;
    for (auto* p = static_cast<VkBaseOutStructure*>(f->pNext); p; p = p->pNext)
        switch (p->sType)
        {
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_COOPERATIVE_MATRIX_FEATURES_KHR:
            all_true(reinterpret_cast<VkPhysicalDeviceCooperativeMatrixFeaturesKHR*>(p));
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT8_FEATURES_EXT:
            all_true(reinterpret_cast<VkPhysicalDeviceShaderFloat8FeaturesEXT*>(p));
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES:
            all_true(reinterpret_cast<VkPhysicalDeviceVulkan11Features*>(p));
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES:
            all_true(reinterpret_cast<VkPhysicalDeviceVulkan12Features*>(p));
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES:
            all_true(reinterpret_cast<VkPhysicalDeviceVulkan13Features*>(p));
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_WORKGROUP_MEMORY_EXPLICIT_LAYOUT_FEATURES_KHR:
            all_true(reinterpret_cast<VkPhysicalDeviceWorkgroupMemoryExplicitLayoutFeaturesKHR*>(p));
            break;
        case VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PIPELINE_ROBUSTNESS_FEATURES_EXT:
            all_true(reinterpret_cast<VkPhysicalDevicePipelineRobustnessFeaturesEXT*>(p));
            break;
        default:
            break;
        }
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceFormatProperties(VkPhysicalDevice, VkFormat, VkFormatProperties* p)
{
    p->linearTilingFeatures = p->optimalTilingFeatures = p->bufferFeatures = ~0u;
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceMemoryProperties(VkPhysicalDevice, VkPhysicalDeviceMemoryProperties* m)
{
    std::memset(m, 0, sizeof *m);
    m->memoryTypeCount = 1;
    m->memoryTypes[0].propertyFlags = VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                                      VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    m->memoryHeapCount = 1;
    m->memoryHeaps[0].size = 16ull << 30;
    m->memoryHeaps[0].flags = VK_MEMORY_HEAP_DEVICE_LOCAL_BIT;
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties(VkPhysicalDevice, VkPhysicalDeviceProperties* p)
{
    std::memset(p, 0, sizeof *p);
    p->apiVersion = VK_API_VERSION_1_3;
    p->vendorID = 0x1002;
    p->limits.timestampPeriod = 1.f;
    p->limits.maxComputeWorkGroupCount[0] = p->limits.maxComputeWorkGroupCount[1] =
        p->limits.maxComputeWorkGroupCount[2] = 65535;
    p->limits.maxComputeWorkGroupInvocations = 1024;
    p->limits.maxComputeWorkGroupSize[0] = p->limits.maxComputeWorkGroupSize[1] = 1024;
    p->limits.maxComputeWorkGroupSize[2] = 64;
    p->limits.maxImageDimension2D = 16384;
    p->limits.maxPushConstantsSize = 256;
    p->limits.maxBoundDescriptorSets = 8;
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties2(VkPhysicalDevice d, VkPhysicalDeviceProperties2* p)
{
    vkGetPhysicalDeviceProperties(d, &p->properties);
    for (auto* s = static_cast<VkBaseOutStructure*>(p->pNext); s; s = s->pNext)
        if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SUBGROUP_SIZE_CONTROL_PROPERTIES)
        {
            auto* sg = reinterpret_cast<VkPhysicalDeviceSubgroupSizeControlProperties*>(s);
            sg->minSubgroupSize = 32;
            sg->maxSubgroupSize = 64;
            sg->maxComputeWorkgroupSubgroups = 32;
            sg->requiredSubgroupSizeStages = VK_SHADER_STAGE_COMPUTE_BIT;
        }
        else if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES)
        {
            auto* drv = reinterpret_cast<VkPhysicalDeviceDriverProperties*>(s);
            std::strcpy(drv->driverName, "vk_stub");
            std::strcpy(drv->driverInfo, "no GPU");
        }
}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceQueueFamilyProperties(VkPhysicalDevice, uint32_t* n,
                                                                    VkQueueFamilyProperties* f)
{
    // Family 0 graphics + compute, family 1 compute only (vkd3d-proton's COMPUTE queues).
    if (!f)
    {
        *n = 2;
        return;
    }
    if (*n > 0)
        f[0] = { VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT | VK_QUEUE_TRANSFER_BIT, 1, 64, { 1, 1, 1 } };
    if (*n > 1)
        f[1] = { VK_QUEUE_COMPUTE_BIT | VK_QUEUE_TRANSFER_BIT, 1, 64, { 1, 1, 1 } };
    *n = std::min(*n, 2u);
}
// No timestamps ever land: the split balance keeps its starting share.
VKAPI_ATTR VkResult VKAPI_CALL vkGetQueryPoolResults(VkDevice, VkQueryPool, uint32_t, uint32_t, size_t, void*,
                                                     VkDeviceSize, VkQueryResultFlags)
{
    return VK_NOT_READY;
}
VKAPI_ATTR VkResult VKAPI_CALL vkQueueSubmit(VkQueue, uint32_t, const VkSubmitInfo*, VkFence) { return VK_SUCCESS; }
VKAPI_ATTR VkResult VKAPI_CALL vkResetDescriptorPool(VkDevice, VkDescriptorPool, VkDescriptorPoolResetFlags)
{
    return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkUpdateDescriptorSets(VkDevice, uint32_t, const VkWriteDescriptorSet*, uint32_t,
                                                  const VkCopyDescriptorSet*)
{
}
VKAPI_ATTR VkResult VKAPI_CALL vkWaitForFences(VkDevice, uint32_t, const VkFence*, VkBool32, uint64_t)
{
    return VK_SUCCESS;
}
}
