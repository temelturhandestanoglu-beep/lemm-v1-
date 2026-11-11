#pragma once
#include "MochizukiStageTiming.h"
#include <vulkan/vulkan.h>
#include <chrono>
#include <vector>

namespace MochizukiTiming {
inline uint64_t ClockNs() {
    return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count());
}
// Optional resources; failure never disables NR. Exactly three actual command
// slots and four endpoints each. Destruction follows the owner's normal drain.
class QueryPool {
    VkDevice device{};
    VkQueryPool pool{};
public:
    uint32_t validBits=0;
    double period=0;
    bool Available() const {return pool!=VK_NULL_HANDLE;}
    bool Create(VkDevice d,VkPhysicalDevice physical,uint32_t family) noexcept {
        try {
            uint32_t count=0;vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,nullptr);
            std::vector<VkQueueFamilyProperties> families(count);
            vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,families.data());
            if(family>=count) return false;
            validBits=families[family].timestampValidBits;
            VkPhysicalDeviceProperties props{};vkGetPhysicalDeviceProperties(physical,&props);
            period=props.limits.timestampPeriod;
            if(validBits<36 || validBits>64 || !std::isfinite(period) || period<=0) return false;
            VkQueryPoolCreateInfo ci{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
            ci.queryType=VK_QUERY_TYPE_TIMESTAMP;ci.queryCount=12;
            VkQueryPool created{};
            if(vkCreateQueryPool(d,&ci,nullptr,&created)!=VK_SUCCESS) return false;
            device=d;pool=created;return true;
        } catch(...) {return false;}
    }
    void Destroy() {if(pool)vkDestroyQueryPool(device,pool,nullptr);pool={};device={};}
    void Reset(VkCommandBuffer c,uint32_t slot) const {if(pool)vkCmdResetQueryPool(c,pool,slot*4,4);}
    void Write(VkCommandBuffer c,uint32_t slot,uint32_t endpoint,VkPipelineStageFlagBits stage) const {
        if(pool)vkCmdWriteTimestamp(c,stage,pool,slot*4+endpoint);
    }
    Queries Read(uint32_t slot,bool stage) const {
        Queries q{};
        if(!pool) return q;
        // A native job writes only the bridge pair: never query unwritten Stage
        // endpoints (VK_NOT_READY must not suppress valid bridge timestamps).
        const uint32_t count=stage?4:2;
        const VkResult result=vkGetQueryPoolResults(device,pool,slot*4,count,count*sizeof(Stamp),&q,
            sizeof(Stamp),VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WITH_AVAILABILITY_BIT);
        if(result!=VK_SUCCESS && result!=VK_NOT_READY) return {};
        return q;
    }
};
static_assert(sizeof(Queries)==4*sizeof(Stamp));
}
