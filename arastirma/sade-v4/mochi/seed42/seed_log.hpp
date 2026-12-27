#pragma once
#include <vulkan/vulkan.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>

// Include once at global scope. Only the observation host links
// -Wl,--wrap=vkCmdPushConstants. No device or command state is changed here.
namespace seed_log42 {
struct Observation {
    bool active{};
    uint32_t pushes{}, hits{}, index{}, seed{}, noise_off{};
};
inline thread_local Observation observation;

inline void inspect(VkShaderStageFlags stages, uint32_t offset, uint32_t size, const void* data) {
    auto& x=observation;
    if (!x.active) return;
    const auto index=x.pushes++;
    if (stages!=VK_SHADER_STAGE_COMPUTE_BIT || offset!=0 || size!=128 || !data) return;
    // nr_graph.cpp:1150,1230,3000. PushFSwin (80) + PushPreImage (48).
    // The post image block also has 128 bytes. Require the unshifted 320x320
    // fused pre grid and the source dimensions before reading any seed.
    uint32_t w[32];
    std::memcpy(w,data,sizeof(w));
    if (w[13]!=80 || w[14]!=80 || w[15]!=0 || w[16]!=0 ||
        w[21]!=320 || w[22]!=320) return;
    if (++x.hits==1) {
        x.index=index;
        x.seed=w[23];        // byte 92
        x.noise_off=w[31];   // byte 124, offset in uint32_t words
    }
}
}

inline void seed_begin() {
    auto& x=seed_log42::observation;
    if (x.active) throw std::runtime_error("nested seed observation");
    x={};
    x.active=true;
}
inline void seed_end() {
    auto& x=seed_log42::observation;
    if (!x.active) throw std::runtime_error("seed observation not started");
    x.active=false;
    if (x.hits!=1) throw std::runtime_error("expected exactly one fused 320x320 pre push");
    std::printf("SEED pushes=%u index=%u seed=%u noise_off=%u\n",
                x.pushes,x.index,x.seed,x.noise_off);
}

extern "C" VKAPI_ATTR void VKAPI_CALL __real_vkCmdPushConstants(
    VkCommandBuffer,VkPipelineLayout,VkShaderStageFlags,uint32_t,uint32_t,const void*);
extern "C" VKAPI_ATTR void VKAPI_CALL __wrap_vkCmdPushConstants(
    VkCommandBuffer cmd,VkPipelineLayout layout,VkShaderStageFlags stages,
    uint32_t offset,uint32_t size,const void* data) {
    seed_log42::inspect(stages,offset,size,data);
    __real_vkCmdPushConstants(cmd,layout,stages,offset,size,data);
}
