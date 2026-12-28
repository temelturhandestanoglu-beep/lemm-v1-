// SPDX-License-Identifier: GPL-3.0-or-later
// Adapted from MatheusFerreiraS/OpenNR-OptiScaler 4865ca776168f9d9ecab3a7151ba009a911f0a85.
// Lemmylevni: opt-in Vulkan, per-device usage, validated DRS and release only on confirmed idle.
#pragma once
#include <upscalers/IFeature_Vk.h>
#include "opensr_api.h"

#include <string>

// OpenSR in Vulkan games: the runtime's kernels on the game's own device, recorded into the game's command buffer
// (Vulkan host, OsrApi2). The device has to be made for it at vkCreateDevice.
namespace OpenSr
{
// Native Vulkan is explicitly selected by VulkanUpscaler=opensr. [OpenSR] Enabled stays D3D12-only.
bool VkWanted();
PFN_vkVoidFunction TrackVkFunction(VkDevice device, const char* name);
uint32_t ImageUsage(VkDevice device, VkImage image, VkFormat format, uint32_t width, uint32_t height,
                    uint32_t mip = 0, uint32_t layer = 0);
// VkWanted when the game first came to Vulkan: a session started with OpenSR gets every device made for it, so that it can be
// picked again after another upscaler and a new device; one started without it keeps its devices as the game asked for them.
bool VkSession();
// At the game's vkCreateDevice (Vulkan_Hooks): out = the create info plus what the kernels need. False when the
// runtime does not offer it here (the reason is kept for VkUsable).
bool PrepareVkDevice(VkPhysicalDevice physicalDevice, uint32_t instanceApiVersion, const VkDeviceCreateInfo* in,
                     VkDeviceCreateInfo* out, void** setup);
// After the create, with the device (null when it failed).
void FinishVkDevice(void* setup, VkPhysicalDevice physicalDevice, VkDevice device);
// The device is gone, or it is a new one at an old one's address.
void ForgetVkDevice(VkDevice device);
void TrackDevice(VkPhysicalDevice physical, VkDevice device, bool sr);
// Whether this device was made for OpenSR and the runtime takes the GPU and an nvngx_dlss.dll; why not otherwise.
// A null device asks about the one the game runs NGX on (or, before the game made one, whether it would be offered).
bool VkUsable(VkDevice device, VkPhysicalDevice physicalDevice, std::string* why = nullptr);
} // namespace OpenSr

class OpenSrFeatureVk : public IFeature_Vk
{
  public:
    OpenSrFeatureVk(unsigned int InHandleId, NVSDK_NGX_Parameter* InParameters);
    ~OpenSrFeatureVk();
    void WithdrawInfo();

    feature_version Version() override { return { 0, 1, 6 }; } // OSR_RUNTIME_VERSION
    Upscaler GetUpscalerType() const override { return Upscaler::OpenSr; }
    bool IsWithDx12() final { return false; }

  protected:
    bool InitInternal(VkCommandBuffer InCmdBuffer, NVSDK_NGX_Parameter* InParameters) override;
    bool EvaluateInternal(VkCommandBuffer InCmdBuffer, NVSDK_NGX_Parameter* InParameters) override;

  private:
    void* _context = nullptr;
    void* _oldContext = nullptr; // Grow's, until the game's recordings with it are done
    bool _resetAfterGap = false;
    uint32_t _invalid = 0;
    OsrVkDevice _vkDevice {};
    OsrCreateInfo _createInfo {};
    std::wstring _dlssPath;
    const OsrApi* _api = nullptr;
    uint32_t _maxRenderWidth = 0;
    uint32_t _maxRenderHeight = 0;
    bool _fellBack = false;
    uint32_t _preset = OSR_PRESET_K;
    // the frame's images, pointed to by the OsrFrame textures while Evaluate runs
    OsrVkImage _images[5] {};

    bool OsrAutoExposure() const;
    void Grow();
    void FallBack(const std::string& why);
};
