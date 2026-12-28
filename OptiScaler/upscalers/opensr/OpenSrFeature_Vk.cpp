// SPDX-License-Identifier: GPL-3.0-or-later
// Adapted from MatheusFerreiraS/OpenNR-OptiScaler 4865ca776168f9d9ecab3a7151ba009a911f0a85.
// Lemmylevni: opt-in Vulkan, per-device usage, validated DRS and release only on confirmed idle.
#include "pch.h"
#include "OpenSrFeature_Vk.h"
#include "OpenSrFeature_Dx12.h"
#include <hooks/Vulkan_Hooks.h>
#include <Config.h>
#include <Util.h>
#include <NVNGX_Parameter.h>
#include <nvsdk_ngx_vk.h>
#include <misc/IdentifyGpu.h>
#include <imgui/ImGuiNotify.hpp>

#include <algorithm>
#include <cmath>
#include <cstring>
#include <format>
#include <mutex>
#include <unordered_map>
#include <vector>

namespace
{
// Image handles may collide across devices. Do not assume usage based on format,
// a descriptor or a previously seen image. Observe only known device dispatches.
struct TrackedDevice
{
    VkPhysicalDevice physical {};
    bool sr = false;
    std::unordered_map<VkImage, VkImageCreateInfo> images;
    std::unordered_map<VkCommandPool, uint32_t> families;
    std::unordered_map<VkCommandBuffer, VkCommandPool> pools;
    std::vector<VkQueueFamilyProperties> properties;
};
std::mutex s_vkMutex;
std::unordered_map<VkDevice, TrackedDevice> s_devices;
std::string s_reason;
constexpr const char* VkOff = "Yerel Vulkan için [Upscalers] VulkanUpscaler=opensr seçip oyunu yeniden başlatın.";

template<typename T> T Original(VkDevice device, const char* name)
{
    return reinterpret_cast<T>(VulkanHooks::GetDeviceProcAddr(device, name));
}

VkResult VKAPI_CALL CreateImage(VkDevice device, const VkImageCreateInfo* info, const VkAllocationCallbacks* a, VkImage* image)
{
    const auto result = Original<PFN_vkCreateImage>(device, "vkCreateImage")(device, info, a, image);
    if (result != VK_SUCCESS || !info)
        return result;
    std::lock_guard lock(s_vkMutex);
    auto it = s_devices.find(device);
    if (it == s_devices.end())
        return result;
    auto& images = it->second.images;
    constexpr VkImageCreateFlags other = VK_IMAGE_CREATE_SPARSE_BINDING_BIT | VK_IMAGE_CREATE_SPARSE_RESIDENCY_BIT |
                                         VK_IMAGE_CREATE_SPARSE_ALIASED_BIT | VK_IMAGE_CREATE_PROTECTED_BIT |
                                         VK_IMAGE_CREATE_SUBSAMPLED_BIT_EXT | VK_IMAGE_CREATE_DISJOINT_BIT;
    if (info->imageType == VK_IMAGE_TYPE_2D && info->samples == VK_SAMPLE_COUNT_1_BIT &&
        info->tiling == VK_IMAGE_TILING_OPTIMAL && !(info->flags & other))
    {
        auto& saved = images[*image] = *info;
        saved.pNext = nullptr;
        saved.pQueueFamilyIndices = nullptr;
    }
    else
        images.erase(*image);
    return result;
}

void VKAPI_CALL DestroyImage(VkDevice device, VkImage image, const VkAllocationCallbacks* a)
{
    {
        std::lock_guard lock(s_vkMutex);
        if (auto it = s_devices.find(device); it != s_devices.end())
            it->second.images.erase(image);
    }
    Original<PFN_vkDestroyImage>(device, "vkDestroyImage")(device, image, a);
}

VkResult VKAPI_CALL CreatePool(VkDevice device, const VkCommandPoolCreateInfo* info, const VkAllocationCallbacks* a,
                              VkCommandPool* pool)
{
    const auto result = Original<PFN_vkCreateCommandPool>(device, "vkCreateCommandPool")(device, info, a, pool);
    if (result == VK_SUCCESS && info)
    {
        std::lock_guard lock(s_vkMutex);
        if (auto it = s_devices.find(device); it != s_devices.end())
            it->second.families[*pool] = info->queueFamilyIndex;
    }
    return result;
}

void VKAPI_CALL DestroyPool(VkDevice device, VkCommandPool pool, const VkAllocationCallbacks* a)
{
    {
        std::lock_guard lock(s_vkMutex);
        if (auto it = s_devices.find(device); it != s_devices.end())
        {
            std::erase_if(it->second.pools, [pool](const auto& entry) { return entry.second == pool; });
            it->second.families.erase(pool);
        }
    }
    Original<PFN_vkDestroyCommandPool>(device, "vkDestroyCommandPool")(device, pool, a);
}

VkResult VKAPI_CALL Allocate(VkDevice device, const VkCommandBufferAllocateInfo* info, VkCommandBuffer* buffers)
{
    const auto result = Original<PFN_vkAllocateCommandBuffers>(device, "vkAllocateCommandBuffers")(device, info, buffers);
    if (result == VK_SUCCESS && info)
    {
        std::lock_guard lock(s_vkMutex);
        if (auto it = s_devices.find(device); it != s_devices.end())
            for (uint32_t i = 0; i < info->commandBufferCount; ++i)
                it->second.pools[buffers[i]] = info->commandPool;
    }
    return result;
}

void VKAPI_CALL FreeBuffers(VkDevice device, VkCommandPool pool, uint32_t count, const VkCommandBuffer* buffers)
{
    {
        std::lock_guard lock(s_vkMutex);
        if (auto it = s_devices.find(device); it != s_devices.end())
            for (uint32_t i = 0; i < count; ++i)
                it->second.pools.erase(buffers[i]);
    }
    Original<PFN_vkFreeCommandBuffers>(device, "vkFreeCommandBuffers")(device, pool, count, buffers);
}

bool CanCompute(VkDevice device, VkCommandBuffer cb)
{
    std::lock_guard lock(s_vkMutex);
    const auto it = s_devices.find(device);
    if (it == s_devices.end() || !it->second.sr)
        return false;
    const auto& d = it->second;
    const auto pool = d.pools.find(cb);
    if (pool == d.pools.end())
        return true; // not seen through GDPA, the NGX compute contract applies
    const auto fam = d.families.find(pool->second);
    return fam == d.families.end() || (fam->second < d.properties.size() &&
           (d.properties[fam->second].queueFlags & VK_QUEUE_COMPUTE_BIT));
}

bool Luid(VkPhysicalDevice physicalDevice, LUID& luid)
{
    VkPhysicalDeviceIDProperties id { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES };
    VkPhysicalDeviceProperties2 props { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2, &id };
    {
        ScopedSkipSpoofingGlobal skipSpoofing {};
        vkGetPhysicalDeviceProperties2(physicalDevice, &props);
    }
    if (!id.deviceLUIDValid)
        return false;
    memcpy(&luid, id.deviceLUID, sizeof(luid));
    return true;
}

void Refused(const std::string& why)
{
    std::lock_guard lock(s_vkMutex);
    s_reason = why;
}
} // namespace

namespace OpenSr
{
PFN_vkVoidFunction TrackVkFunction(VkDevice device, const char* name)
{
    std::lock_guard lock(s_vkMutex);
    if (!s_devices.contains(device))
        return nullptr;
    if (!std::strcmp(name, "vkCreateImage")) return (PFN_vkVoidFunction) CreateImage;
    if (!std::strcmp(name, "vkDestroyImage")) return (PFN_vkVoidFunction) DestroyImage;
    if (!std::strcmp(name, "vkCreateCommandPool")) return (PFN_vkVoidFunction) CreatePool;
    if (!std::strcmp(name, "vkDestroyCommandPool")) return (PFN_vkVoidFunction) DestroyPool;
    if (!std::strcmp(name, "vkAllocateCommandBuffers")) return (PFN_vkVoidFunction) Allocate;
    if (!std::strcmp(name, "vkFreeCommandBuffers")) return (PFN_vkVoidFunction) FreeBuffers;
    return nullptr;
}

uint32_t ImageUsage(VkDevice device, VkImage image, VkFormat format, uint32_t width, uint32_t height,
                    uint32_t mip, uint32_t layer)
{
    std::lock_guard lock(s_vkMutex);
    auto d = s_devices.find(device);
    if (d == s_devices.end())
        return 0;
    const auto it = d->second.images.find(image);
    if (it == d->second.images.end())
        return 0;
    const auto& i = it->second;
    return i.format == format && mip < 32 && mip < i.mipLevels && layer < i.arrayLayers &&
           width <= (std::max)(i.extent.width >> mip, 1u) && height <= (std::max)(i.extent.height >> mip, 1u)
               ? i.usage : 0;
}

bool VkWanted() { return Config::Instance()->VulkanUpscaler.value_or_default() == Upscaler::OpenSr; }

bool VkSession()
{
    static const bool wanted = VkWanted();
    return wanted;
}

void ForgetVkDevice(VkDevice device)
{
    std::lock_guard lock(s_vkMutex);
    s_devices.erase(device);
}

void TrackDevice(VkPhysicalDevice physical, VkDevice device, bool sr)
{
    uint32_t n = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &n, nullptr);
    std::vector<VkQueueFamilyProperties> props(n);
    vkGetPhysicalDeviceQueueFamilyProperties(physical, &n, props.data());
    std::lock_guard lock(s_vkMutex);
    auto& entry = s_devices[device];
    entry.physical = physical;
    entry.sr |= sr;
    entry.properties = std::move(props);
    if (sr)
        s_reason.clear();
}

bool PrepareVkDevice(VkPhysicalDevice physicalDevice, uint32_t instanceApiVersion, const VkDeviceCreateInfo* in,
                     VkDeviceCreateInfo* out, void** setup)
{
    *setup = nullptr;

    if (!VkSession())
    {
        Refused(VkOff);
        return false;
    }

    std::string why;
    LUID luid {};
    const OsrApi2* api = nullptr;

    if (!Luid(physicalDevice, luid))
        why = "the Vulkan device has no LUID";
    else if ((api = Api2()) == nullptr)
        why = "OpenSrRuntime.dll has no Vulkan host (ABI 2)";
    // the kernels are SPIR-V 1.6 with 1.2 / 1.3 features: the game's instance has to allow 1.3 (the native opensr selection requests it)
    else if (instanceApiVersion < VK_API_VERSION_1_3)
        why = std::format("the game's Vulkan instance is {}.{}, OpenSR needs 1.3 (set [Upscalers] VulkanUpscaler=opensr and restart the game)",
                          VK_API_VERSION_MAJOR(instanceApiVersion), VK_API_VERSION_MINOR(instanceApiVersion));

    if (!why.empty())
    {
        Refused(why);
        return false;
    }

    int32_t rc;
    {
        ScopedSkipSpoofingGlobal skipSpoofing {};
        rc = api->PrepareVkDevice(physicalDevice, in, out, setup);
    }

    if (rc != OSR_OK)
    {
        *setup = nullptr;
        Refused(LastError());
        return false;
    }

    LOG_INFO("OpenSR Vulkan: the runtime's extensions, features and queue go into the game's device ({} extensions, {} "
             "queue families)",
             out->enabledExtensionCount, out->queueCreateInfoCount);
    return true;
}

void FinishVkDevice(void* setup, VkPhysicalDevice physicalDevice, VkDevice device)
{
    const auto* api = Api2();
    if (!setup || !api)
        return;
    if (api->FinishVkDevice(setup, device) != OSR_OK || !device)
    {
        Refused("Vulkan aygıtı OpenSR gereksinimlerini karşılamadı.");
        return;
    }
    TrackDevice(physicalDevice, device, true);
}

bool VkUsable(VkDevice device, VkPhysicalDevice physicalDevice, std::string* why)
{
    if (!device)
        device = State::Instance().currentVkDevice;
    std::string reason;
    {
        std::lock_guard lock(s_vkMutex);
        auto it = s_devices.find(device);
        if (it == s_devices.end() || !it->second.sr || (physicalDevice && physicalDevice != it->second.physical))
            reason = s_reason.empty() ? VkOff : s_reason;
        else
            physicalDevice = it->second.physical;
    }
    LUID luid {};
    if (reason.empty() && !Luid(physicalDevice, luid))
        reason = "Vulkan bağdaştırıcısının kimliği doğrulanamadı.";
    if (reason.empty() && !Usable(luid))
        reason = Reason();
    if (why)
        *why = reason;
    return reason.empty();
}
} // namespace OpenSr

OpenSrFeatureVk::OpenSrFeatureVk(unsigned int InHandleId, NVSDK_NGX_Parameter* InParameters)
    : IFeature(InHandleId, InParameters), IFeature_Vk(InHandleId, InParameters)
{
    if (const auto* table = OpenSr::Api2())
        _api = &table->v1;
    _moduleLoaded = _api != nullptr;
}

void OpenSrFeatureVk::WithdrawInfo()
{
    OpenSr::ClearInfoContext(_context);
}

OpenSrFeatureVk::~OpenSrFeatureVk()
{
    if (State::Instance().isShuttingDown || _context == nullptr)
        return;

    // the host waits for the device before releasing a feature (NVSDK_NGX_VULKAN_ReleaseFeature, ChangeFeature)
    OpenSr::ClearInfoContext(_context);
    if (_oldContext != nullptr)
        _api->Destroy(_oldContext);
    _api->Destroy(_context);
    _context = nullptr;
}

bool OpenSrFeatureVk::InitInternal(VkCommandBuffer InCmdBuffer, NVSDK_NGX_Parameter* InParameters)
{
    if (IsInited())
        return true;

    if (!InParameters || !ModuleLoaded() || Device == VK_NULL_HANDLE)
        return false;

    _initParameters = SetInitParameters(InParameters);

    if (!_initParameters)
        return false;

    LUID luid {};
    if (!Luid(PhysicalDevice, luid) || !OpenSr::Usable(luid, true))
    {
        LOG_WARN("OpenSR Vulkan: {}", OpenSr::Reason());
        return false;
    }
    if (std::string why; !OpenSr::VkUsable(Device, PhysicalDevice, &why))
    {
        LOG_ERROR("OpenSR Vulkan: not usable: {}", why);
        return false;
    }

    _maxRenderWidth = RenderWidth();
    _maxRenderHeight = RenderHeight();

    // display-size motion vectors would be cut to the render size the dual feature gives as the target
    if (!LowResMV() && DualFeatureSplit())
    {
        LOG_WARN("OpenSR: not used for this feature: display-size motion vectors with the DLSS-NR dual feature");
        return false;
    }

    const int flags = (IsHdr() ? NVSDK_NGX_DLSS_Feature_Flags_IsHDR : 0) |
                      (LowResMV() ? NVSDK_NGX_DLSS_Feature_Flags_MVLowRes : 0);
    if (const auto why = OpenSr::Refusal(flags, _maxRenderWidth, _maxRenderHeight, TargetWidth(), TargetHeight());
        !why.empty())
    {
        LOG_WARN("OpenSR: not used for this feature: {}", why);
        return false;
    }

    const auto dlss = OpenSr::DlssPath();
    _preset = OpenSr::PresetFromConfig();

    OsrVkDevice vd { sizeof(vd), VK_API_VERSION_1_3, Instance, PhysicalDevice, Device };
    OsrCreateInfo info {};
    info.size = sizeof(info);
    info.preset = _preset;
    info.backend = OSR_BACKEND_VULKAN_HOST;
    info.vk_device = &vd;
    info.max_render_width = _maxRenderWidth;
    info.max_render_height = _maxRenderHeight;
    info.output_width = TargetWidth();
    info.output_height = TargetHeight();
    info.dlss_path = dlss.c_str();
    info.flags = (IsHdr() ? OSR_CREATE_HDR : 0) | (LowResMV() ? OSR_CREATE_MV_LOW_RES : 0) |
                 (DepthInverted() ? OSR_CREATE_DEPTH_INVERTED : 0) | (JitteredMV() ? OSR_CREATE_MV_JITTERED : 0) |
                 (OsrAutoExposure() ? OSR_CREATE_AUTO_EXPOSURE : 0);
    info.options = OpenSr::Options() | OSR_OPTION_VK_USAGE;
    int32_t rc;
    {
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedNoReShadeLayer noReShadeLayer {};
        ScopedCreatingD3DDevice creatingDevice {};
        ScopedSkipSpoofingGlobal skipSpoofing {};
        rc = OpenSr::Create(*_api, info, &_context);
        _preset = info.preset;
    }
    if (rc != OSR_OK || !_context)
    {
        LOG_ERROR("OpenSR Vulkan: Create rc={}: {}", rc, OpenSr::LastError());
        _context = nullptr;
        return false;
    }

    _vkDevice = vd;
    _dlssPath = dlss;
    _createInfo = info;
    _createInfo.vk_device = &_vkDevice;
    _createInfo.dlss_path = _dlssPath.c_str();

    OpenSr::SetInfoContext(_context);
    LOG_INFO("OpenSR: created on the game's Vulkan device, preset {}, render {}x{} -> output {}x{} (display {}x{}), "
             "colour {}, depth {}, MV {} {}, exposure {}, weights from {}",
             _preset == OSR_PRESET_M ? "M" : _preset == OSR_PRESET_L ? "L" : "K", _maxRenderWidth, _maxRenderHeight,
             TargetWidth(), TargetHeight(), DisplayWidth(), DisplayHeight(), IsHdr() ? "HDR" : "LDR",
             DepthInverted() ? "reversed Z" : "standard Z", LowResMV() ? "render-size" : "display-size",
             JitteredMV() ? "jittered" : "not jittered", OsrAutoExposure() ? "auto" : "the game's texture",
             wstring_to_string(dlss));
    LOG_WARN("OpenSR on Vulkan is experimental: compare the GPU time with FSR");

    SetInit(true);
    return true;
}

// The game's AutoExposure flag or the INI's, as on D3D12
bool OpenSrFeatureVk::OsrAutoExposure() const
{
    const auto& cfg = *Config::Instance();
    return cfg.AutoExposure.has_value() ? cfg.AutoExposure.value()
                                        : (GetFeatureFlags() & NVSDK_NGX_DLSS_Feature_Flags_AutoExposure) != 0;
}

// As on D3D12
void OpenSrFeatureVk::Grow()
{
    OsrCreateInfo info = _createInfo;
    info.max_render_width = info.output_width;
    info.max_render_height = info.output_height;

    void* context = nullptr;
    int32_t rc;
    {
        ScopedSkipVulkanHooks skipVulkanHooks {};
        ScopedNoReShadeLayer noReShadeLayer {};
        ScopedCreatingD3DDevice creatingDevice {};
        ScopedSkipSpoofingGlobal skipSpoofing {};
        rc = _api->Create(&info, &context);
    }

    if (rc != OSR_OK || context == nullptr)
    {
        LOG_WARN("OpenSR: render {}x{} past the {}x{} it was created with, and a larger context rc={}: {}", RenderWidth(),
                 RenderHeight(), _maxRenderWidth, _maxRenderHeight, rc, OpenSr::LastError());
        FallBack("DRS büyütme başarısız, kırpılmış kare gönderilmedi");
        return;
    }

    LOG_INFO("OpenSR: render {}x{} past the {}x{} it was created with, takes up to {}x{} now", RenderWidth(), RenderHeight(),
             _maxRenderWidth, _maxRenderHeight, info.max_render_width, info.max_render_height);
    OpenSr::ClearInfoContext(_context);
    OpenSr::SetInfoContext(context);
    _oldContext = _context;
    // Grow allocates the full output once. Keep the prior recording until device idle.
    _resetAfterGap = true;
    _context = context;
    _maxRenderWidth = info.max_render_width;
    _maxRenderHeight = info.max_render_height;
}

void OpenSrFeatureVk::FallBack(const std::string& why)
{
    if (_fellBack)
        return;

    _fellBack = true;
    LOG_ERROR("OpenSR: {}; switching to FSR", why);
    ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "OpenSR stopped, the upscaler goes back to FSR (see the log)" });
    auto& state = State::Instance();
    state.newBackend = Upscaler::FSR22;
    state.changeBackend[Handle()->Id] = true;
}

bool OpenSrFeatureVk::EvaluateInternal(VkCommandBuffer InCmdBuffer, NVSDK_NGX_Parameter* InParameters)
{
    if (!InCmdBuffer || !InParameters || !IsInited() || !_context || _fellBack)
        return false;
    if (!CanCompute(Device, InCmdBuffer))
    {
        FallBack("Vulkan kuyruğu hesaplama için uygun değil");
        return false;
    }
    const OsrApi& api = *_api;
    if (_frameCount % 30 == 0)
    {
        OsrInfo info {};
        info.size = sizeof(info);

        if (api.GetInfo(_context, &info) == OSR_OK)
        {
            if (_frameCount % 600 == 0)
                LOG_INFO("OpenSR: {}, {} frames, GPU {:.2f} ms (avg {:.2f}: copies {:.2f}, input {:.2f}, network {:.2f}, "
                         "output {:.2f}), network {}x{}, Vulkan",
                         info.message, info.frames, info.gpu_ms_last, info.gpu_ms_average, info.gpu_ms_parts[0],
                         info.gpu_ms_parts[1], info.gpu_ms_parts[2], info.gpu_ms_parts[3], info.network_width,
                         info.network_height);

            if (info.state == OSR_STATE_FAILED)
            {
                const auto why = std::format("the runtime failed: {}", info.message);

                FallBack(why);
                return false;
            }
        }
    }

    // The NGX SR contract uses read-only inputs and a GENERAL output. RR overrides are unrelated.
    constexpr uint32_t read = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;

    const auto texture = [&](const char* key, OsrVkImage& image, uint32_t layout)
    {
        OsrTexture t {};
        void* p = nullptr;
        if (InParameters->Get(key, &p) != NVSDK_NGX_Result_Success || p == nullptr)
            return t;
        const auto* resource = static_cast<NVSDK_NGX_Resource_VK*>(p);
        if (resource->Type != NVSDK_NGX_RESOURCE_VK_TYPE_VK_IMAGEVIEW || resource->Resource.ImageViewInfo.Image == VK_NULL_HANDLE)
            return t;
        const auto& v = resource->Resource.ImageViewInfo;
        image = { reinterpret_cast<uint64_t>(v.Image),
                  reinterpret_cast<uint64_t>(v.ImageView),
                  (uint32_t) v.Format,
                  v.Width,
                  v.Height,
                  OpenSr::ImageUsage(Device, v.Image, v.Format, v.Width, v.Height, v.SubresourceRange.baseMipLevel,
                             v.SubresourceRange.baseArrayLayer),
                  v.SubresourceRange.baseMipLevel,
                  v.SubresourceRange.baseArrayLayer };
        t.resource = &image;
        t.state = layout;
        return t;
    };

    OsrFrame frame {};
    frame.size = sizeof(frame);
    frame.color = texture(NVSDK_NGX_Parameter_Color, _images[0], read);
    frame.depth = texture(NVSDK_NGX_Parameter_Depth, _images[1], read);
    frame.motion = texture(NVSDK_NGX_Parameter_MotionVectors, _images[2], read);
    if (!OsrAutoExposure())
        frame.exposure = texture(NVSDK_NGX_Parameter_ExposureTexture, _images[3], read);
    frame.output = texture(NVSDK_NGX_Parameter_Output, _images[4], VK_IMAGE_LAYOUT_GENERAL);

    // display-size motion vectors: K does not read depth (L and M always do)
    if (frame.color.resource == nullptr || (frame.depth.resource == nullptr && (LowResMV() || _preset != OSR_PRESET_K)) ||
        frame.motion.resource == nullptr || frame.output.resource == nullptr)
    {
        FallBack(std::format("the game gave no {}", frame.color.resource == nullptr    ? "colour"
                                                    : frame.motion.resource == nullptr ? "motion vectors"
                                                    : frame.depth.resource == nullptr  ? "depth"
                                                                                       : "output"));
        return false;
    }

    const auto previousWidth = RenderWidth(), previousHeight = RenderHeight();
    GetRenderResolution(InParameters, &frame.render_width, &frame.render_height);

    InParameters->Get(NVSDK_NGX_Parameter_Jitter_Offset_X, &frame.jitter_x);
    InParameters->Get(NVSDK_NGX_Parameter_Jitter_Offset_Y, &frame.jitter_y);
    if (!std::isfinite(frame.jitter_x))
        frame.jitter_x = 0.0f;
    if (!std::isfinite(frame.jitter_y))
        frame.jitter_y = 0.0f;

    // A missing, non-finite or zero component counts as one, as NGX does; a negative one is the game's axis.
    if (InParameters->Get(NVSDK_NGX_Parameter_MV_Scale_X, &frame.mv_scale_x) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.mv_scale_x) || frame.mv_scale_x == 0.0f)
        frame.mv_scale_x = 1.0f;
    if (InParameters->Get(NVSDK_NGX_Parameter_MV_Scale_Y, &frame.mv_scale_y) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.mv_scale_y) || frame.mv_scale_y == 0.0f)
        frame.mv_scale_y = 1.0f;

    if (InParameters->Get(NVSDK_NGX_Parameter_DLSS_Pre_Exposure, &frame.pre_exposure) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.pre_exposure) || frame.pre_exposure <= 0.0f)
        frame.pre_exposure = 1.0f;
    if (InParameters->Get(NVSDK_NGX_Parameter_DLSS_Exposure_Scale, &frame.exposure_scale) != NVSDK_NGX_Result_Success ||
        !std::isfinite(frame.exposure_scale) || frame.exposure_scale <= 0.0f)
        frame.exposure_scale = 1.0f;

    if (uint32_t reset = 0; InParameters->Get(NVSDK_NGX_Parameter_Reset, &reset) == NVSDK_NGX_Result_Success && reset == 1)
        frame.flags |= OSR_FRAME_RESET;

    const auto subrect = [InParameters](OsrTexture& t, const char* baseX, const char* baseY)
    {
        InParameters->Get(baseX, &t.x);
        InParameters->Get(baseY, &t.y);
    };
    subrect(frame.color, NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X, NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_Y);
    subrect(frame.depth, NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X, NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y);
    subrect(frame.motion, NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X, NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y);

    // RCAS, output scaling and other intermediate targets start at (0, 0).
    if (!_intermediateOutput)
        subrect(frame.output, NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_X,
                NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y);

    const auto fits = [](const OsrTexture& t, uint32_t w, uint32_t h)
    {
        if (!t.resource)
            return false;
        const auto& im = *static_cast<const OsrVkImage*>(t.resource);
        return uint64_t(t.x) + w <= im.width && uint64_t(t.y) + h <= im.height;
    };
    const auto w = frame.render_width, h = frame.render_height;
    const auto ow = _createInfo.output_width, oh = _createInfo.output_height;
    if (!w || !h || w > ow || h > oh || !fits(frame.color, w, h) ||
        ((LowResMV() || _preset != OSR_PRESET_K) && !fits(frame.depth, w, h)) ||
        !fits(frame.motion, LowResMV() ? w : ow, LowResMV() ? h : oh) ||
        (frame.exposure.resource && !fits(frame.exposure, 1, 1)) || !fits(frame.output, ow, oh) ||
        _images[4].image == _images[0].image || _images[4].image == _images[2].image ||
        (frame.depth.resource && _images[4].image == _images[1].image) ||
        (frame.exposure.resource && _images[4].image == _images[3].image))
    {
        _renderWidth = previousWidth;
        _renderHeight = previousHeight;
        _resetAfterGap = true;
        if (++_invalid >= 3)
            FallBack("Üç ardışık geçersiz Vulkan görüntü alanı");
        return false;
    }
    if (w > _maxRenderWidth || h > _maxRenderHeight)
    {
        Grow();
        if (_fellBack)
            return false;
    }
    if (_resetAfterGap)
        frame.flags |= OSR_FRAME_RESET;
    if (const int32_t rc = api.Evaluate(_context, &frame, InCmdBuffer); rc != OSR_OK)
    {
        FallBack(std::format("Evaluate rc={}: {}", rc, OpenSr::LastError()));
        return false;
    }
    _invalid = 0;
    _resetAfterGap = false;

    if (_frameCount == 0)
        LOG_INFO("OpenSR: first frame {}x{} -> {}x{}, VkFormat colour {} depth {} motion {} output {} exposure {}, "
                 "inputs {}, usage {:x} {:x} {:x} {:x} (0: not known, copied), pre-exposure {:.3f}, MV scale {:.1f} x {:.1f}",
                 frame.render_width, frame.render_height, TargetWidth(), TargetHeight(), _images[0].format,
                 frame.depth.resource != nullptr ? (int) _images[1].format : -1, _images[2].format, _images[4].format,
                 frame.exposure.resource != nullptr ? (int) _images[3].format : -1,
                 read == VK_IMAGE_LAYOUT_GENERAL ? "GENERAL" : "SHADER_READ_ONLY_OPTIMAL", _images[0].usage,
                 frame.depth.resource != nullptr ? _images[1].usage : 0, _images[2].usage, _images[4].usage, frame.pre_exposure,
                 frame.mv_scale_x, frame.mv_scale_y);


    _hasColor = true;
    _hasDepth = frame.depth.resource != nullptr;
    _hasMV = true;
    _hasOutput = true;
    _hasExposure = frame.exposure.resource != nullptr;
    _frameCount++;
    return true;
}
