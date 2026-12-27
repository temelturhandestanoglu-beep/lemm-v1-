#pragma once

#include "SysUtils.h"
#include <atomic>

#include "IFeature_Vk.h"

#include <inputs/NVNGX_DLSS.h>

class FeatureProvider_Vk
{
    inline static std::atomic<bool> bridgeBlocked { false };

  public:
    static void BlockBridge() { bridgeBlocked = true; }
    static void ReleaseParameters(ContextData<IFeature_Vk>& context);
    static bool CanSwitch(ContextData<IFeature_Vk>& context, VkDevice device);

    static bool GetFeature(Upscaler upscaler, UINT handleId, NVSDK_NGX_Parameter* parameters,
                           std::unique_ptr<IFeature_Vk>* feature);

    static bool CanDrain(ContextData<IFeature_Vk>& context, VkDevice device);

    static bool ChangeFeature(Upscaler upscaler, VkInstance instance, VkPhysicalDevice pd, VkDevice device,
                              VkCommandBuffer cmdBuffer, PFN_vkGetInstanceProcAddr gipa, PFN_vkGetDeviceProcAddr gdpa,
                              UINT handleId, NVSDK_NGX_Parameter* parameters, ContextData<IFeature_Vk>* contextData);
};
