#pragma once
// Diagnostic host only. Route 0 = unchanged, 1 = change the pre counter only,
// 2 = same unmodified push with both slots addressing one feature.
#include <vulkan/vulkan.h>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>
struct Route {
    bool active{};
    uint32_t mode{}, frame{}, pass{}, feature{}, calls{}, hits{}, original{}, sent{}, noise{};
};
inline thread_local Route route;
inline void start_route(uint32_t mode, uint32_t t, uint32_t pass, uint32_t feature) {
    if(route.active || mode>2) throw std::runtime_error("bad route");
    route={true,mode,t,pass,feature};
}
inline void end_route() {
    auto& r=route;
    if(!r.active || r.hits!=1) throw std::runtime_error("missing unique pre push");
    r.active=false;
    std::printf("ROUTE mode=%u frame=%u pass=%u feature=%u pushes=%u original=%u sent=%u noise=%u\n",
        r.mode,r.frame,r.pass,r.feature,r.calls,r.original,r.sent,r.noise);
}
extern "C" VKAPI_ATTR void VKAPI_CALL __real_vkCmdPushConstants(
    VkCommandBuffer,VkPipelineLayout,VkShaderStageFlags,uint32_t,uint32_t,const void*);
extern "C" VKAPI_ATTR void VKAPI_CALL __wrap_vkCmdPushConstants(
    VkCommandBuffer cmd,VkPipelineLayout layout,VkShaderStageFlags stages,
    uint32_t offset,uint32_t size,const void* data) {
    auto& r=route;
    uint32_t w[32];
    if(r.active) {
        const auto index=r.calls++;
        if(stages==VK_SHADER_STAGE_COMPUTE_BIT && !offset && size==128 && data) {
            std::memcpy(w,data,128);
            if(w[13]==80 && w[14]==80 && !w[15] && !w[16] && w[21]==320 && w[22]==320) {
                if(index!=0 || ++r.hits!=1 || (w[31]>0)!=(r.frame==0) ||
                   w[23]!=(r.mode==2 ? r.frame : (r.frame+1)/2))
                    throw std::runtime_error("unexpected pre push");
                r.original=w[23];
                r.noise=w[31];
                if(r.mode==1 && r.frame>0) { w[23]=r.frame; data=w; }
                r.sent=w[23];
            }
        }
    }
    __real_vkCmdPushConstants(cmd,layout,stages,offset,size,data);
}
