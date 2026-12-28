#include <pch.h>
#include "FeatureProvider_Vk.h"

#include "Util.h"
#include "Config.h"

#include "NVNGX_Parameter.h"

#include "upscalers/fsr2/FSR2Feature_Vk.h"
#include "upscalers/dlss/DLSSFeature_Vk.h"
#include "upscalers/dlss/DLSSFeature_VkOnDx12.h"
#include "upscalers/dlssd/DLSSDFeature_Vk.h"
#include "upscalers/fsr2_212/FSR2Feature_Vk_212.h"
#include "upscalers/fsr2_212/FSR2Feature_VkOnDx12_212.h"
#include "upscalers/ffx/FFXFeature_Vk.h"
#include "upscalers/xess/XeSSFeature_Vk.h"
#include "upscalers/ffx/FFXFeature_VkOn12.h"
#include <misc/IdentifyGpu.h>
#include <dlssnr/amd/AmdBridge.h>
#include "upscalers/opennr_rr/OpenNrRrFeature_Dx12.h"
#include "upscalers/opennr_rr/OpenNrRrFeature_Vk.h"
#include "upscalers/opensr/OpenSrFeature_Vk.h"

bool FeatureProvider_Vk::GetFeature(Upscaler upscaler, UINT handleId, NVSDK_NGX_Parameter* parameters,
                                    std::unique_ptr<IFeature_Vk>* feature)
{
    State& state = State::Instance();
    Config& cfg = *Config::Instance();
    auto primaryGpu = IdentifyGpu::getPrimaryGpu();
    const bool dlssCapableForThisProcess = primaryGpu.dlssCapable;

    switch (upscaler)
    {
    case Upscaler::XeSS:
        *feature = std::make_unique<XeSSFeature_Vk>(handleId, parameters);
        break;

    case Upscaler::FSR21:
        *feature = std::make_unique<FSR2FeatureVk212>(handleId, parameters);
        break;

    case Upscaler::FSR21_on12:
        // An ini that still names fsr21_12 gets the native one: the w/Dx12 FSR is no longer offered on Vulkan.
        *feature = std::make_unique<FSR2FeatureVk212>(handleId, parameters);
        upscaler = Upscaler::FSR21;
        break;

    case Upscaler::FSR22:
        *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
        break;

    case Upscaler::FFX:
        *feature = std::make_unique<FFXFeatureVk>(handleId, parameters);
        break;

    case Upscaler::FFX_on12:
        *feature = std::make_unique<FFXFeatureVk>(handleId, parameters);
        upscaler = Upscaler::FFX;
        break;

    case Upscaler::DLSS:
        if (dlssCapableForThisProcess && state.NVNGX_DLSS_Path.has_value())
        {
            *feature = std::make_unique<DLSSFeatureVk>(handleId, parameters);
            break;
        }
        else
        {
            *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
            upscaler = Upscaler::FSR22;
            break;
        }

    case Upscaler::DLSS_on12:
        if (!bridgeBlocked && dlssCapableForThisProcess && state.NVNGX_DLSS_Path.has_value())
        {
            *feature = std::make_unique<DLSSFeatureVkOnDx12>(handleId, parameters);
            break;
        }
        else
        {
            *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
            upscaler = Upscaler::FSR22;
            break;
        }

    case Upscaler::OpenSr:
        *feature = std::make_unique<OpenSrFeatureVk>(handleId, parameters);
        break;

    case Upscaler::OpenNrRr:
        *feature = std::make_unique<OpenNrRrFeatureVk>(handleId, parameters);

        if ((*feature)->ModuleLoaded())
            break;

        *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
        upscaler = Upscaler::FSR22;
        break;

    case Upscaler::DLSSD:
        if (dlssCapableForThisProcess && state.NVNGX_DLSSD_Path.has_value())
        {
            *feature = std::make_unique<DLSSDFeatureVk>(handleId, parameters);
            break;
        }
        else
        {
            *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
            upscaler = Upscaler::FSR22;
            break;
        }

    default:
        *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
        upscaler = Upscaler::FSR22;
        break;
    }

    const bool requestedSr = upscaler == Upscaler::OpenSr;
    bool loaded = (*feature)->ModuleLoaded();

    if (!loaded)
    {
        // Fail after the constructor
        ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "Falling back to FSR 2.2" });
        *feature = std::make_unique<FSR2FeatureVk>(handleId, parameters);
        upscaler = Upscaler::FSR22;
        loaded = true; // Assuming the fallback always loads successfully
    }

    // DLSSD is stored in the config as DLSS; OpenRR is never the upscaler a Super Resolution request gets
    if (upscaler == Upscaler::DLSSD)
        upscaler = Upscaler::DLSS;

    if (upscaler != Upscaler::OpenNrRr && !requestedSr && cfg.VulkanUpscaler.value_or_default() != Upscaler::OpenSr)
        cfg.VulkanUpscaler = upscaler;

    return loaded;
}

bool FeatureProvider_Vk::CanDrain(ContextData<IFeature_Vk>& context, VkDevice device)
{
    // Never use a wall clock or a finished D3D12 fence as proof that Vulkan
    // completed the final barrier command buffer. Leave the existing device-idle
    // call in charge of that proof, but only once the interop dependency cleared.
    for (const auto& bridge : context.pendingBridges)
        if (bridge->GetDevice() != device || !bridge->BridgeRetired())
            return false;
    return true;
}

bool FeatureProvider_Vk::CanSwitch(ContextData<IFeature_Vk>& context, VkDevice device)
{
    // One failed bridge can be held while the native fallback runs. Never
    // accumulate additional backends or wait on an unresolved GPU dependency.
    if (context.pendingBridges.empty())
        return true;
    if (!device || !CanDrain(context, device) || vkDeviceWaitIdle(device) != VK_SUCCESS)
        return false;
    context.pendingBridges.clear();
    return true;
}

void FeatureProvider_Vk::ReleaseParameters(ContextData<IFeature_Vk>& context)
{
    if (context.createParamsOwned && context.createParams)
        TryDestroyNGXParameters(context.createParams, NVNGXProxy::VULKAN_DestroyParameters());
    context.createParams = nullptr;
    context.createParamsOwned = false;
}

// The game may replace or refill the borrowed parameter block between phases.
static void ApplyVkCreateSize(ContextData<IFeature_Vk>& context, NVSDK_NGX_Parameter* parameters)
{
    if (!context.createParamsOwned)
        context.createParams = parameters;
    auto* params = context.createParams;
    params->Set(NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags, context.createFlags);
    params->Set(NVSDK_NGX_Parameter_Width, context.createWidth);
    params->Set(NVSDK_NGX_Parameter_Height, context.createHeight);
    params->Set(NVSDK_NGX_Parameter_OutWidth, context.createOutWidth);
    params->Set(NVSDK_NGX_Parameter_OutHeight, context.createOutHeight);
    params->Set(NVSDK_NGX_Parameter_PerfQualityValue, context.createQuality);
    if (context.featureID == NVSDK_NGX_Feature_RayReconstruction)
        DLSSDFeature::SyncCreateParams(params);
}

bool FeatureProvider_Vk::ChangeFeature(Upscaler upscaler, VkInstance instance, VkPhysicalDevice pd, VkDevice device,
                                       VkCommandBuffer cmdBuffer, PFN_vkGetInstanceProcAddr gipa,
                                       PFN_vkGetDeviceProcAddr gdpa, UINT handleId, NVSDK_NGX_Parameter* parameters,
                                       ContextData<IFeature_Vk>* contextData)
{
    State& state = State::Instance();
    Config& cfg = *Config::Instance();

    const bool dlssOnNonCapable = !IdentifyGpu::getPrimaryGpu().dlssCapable &&
                                  (state.newBackend == Upscaler::DLSS || state.newBackend == Upscaler::DLSS_on12);
    const bool rrFeature = contextData->featureID == NVSDK_NGX_Feature_RayReconstruction;

    // A recreated OpenRR stays OpenRR; the config only names Super Resolution upscalers
    if (state.newBackend == Upscaler::Reset && rrFeature && contextData->feature != nullptr &&
        contextData->feature->GetUpscalerType() == Upscaler::OpenNrRr)
        state.newBackend = Upscaler::OpenNrRr;

    if (state.newBackend == Upscaler::Reset || dlssOnNonCapable)
        state.newBackend = cfg.VulkanUpscaler.value_or_default();

    if (state.newBackend == Upscaler::OpenSr && rrFeature)
    {
        state.newBackend = Upscaler::Reset;
        state.changeBackend[handleId] = false;
        return true;
    }

    // OpenRR only takes a Ray Reconstruction feature on the device made for it
    if (state.newBackend == Upscaler::OpenNrRr && contextData->changeBackendCounter == 0)
    {
        std::string why;
        if (!rrFeature || !OpenNrRr::VkUsable(device, pd, &why))
        {
            LOG_WARN("OpenRR not taken: {}", rrFeature ? why : "not a Ray Reconstruction feature");
            state.newBackend = Upscaler::Reset;
            state.changeBackend[handleId] = false;
            return true;
        }
    }

    contextData->changeBackendCounter++;

    LOG_INFO("changeBackend is true, counter: {0}", contextData->changeBackendCounter);

    // first release everything
    if (contextData->changeBackendCounter == 1)
    {
        if (contextData->feature != nullptr)
        {
            LOG_INFO("changing backend to {0}", UpscalerDisplayName(state.newBackend));

            auto* dc = contextData->feature.get();
            const bool hadPending = !contextData->pendingBridges.empty();
            const bool failed = dc->BridgeFailed();
            if (!CanSwitch(*contextData, device) ||
                (!hadPending && !failed && (!device || vkDeviceWaitIdle(device) != VK_SUCCESS)))
            {
                LOG_WARN("Vulkan switch deferred, keeping current backend until GPU completion");
                state.newBackend = Upscaler::Reset;
                state.changeBackend[handleId] = false;
                contextData->changeBackendCounter = 0;
                return dc->IsInited();
            }
            ReleaseParameters(*contextData);
            // Use given params if using DLSS passthrough
            const bool isPassthrough = state.newBackend == Upscaler::DLSSD || state.newBackend == Upscaler::DLSS ||
                                       state.newBackend == Upscaler::DLSS_on12;

            contextData->createParams = isPassthrough ? parameters : GetNGXParameters(API::Vulkan, false);
            contextData->createParamsOwned = !isPassthrough;
            if (!contextData->createParams)
            {
                contextData->changeBackendCounter = 0;
                return false;
            }
            contextData->createFlags = dc->GetFeatureFlags();
            contextData->createWidth = dc->RenderWidth();
            contextData->createHeight = dc->RenderHeight();
            contextData->createOutWidth = dc->DisplayWidth();
            contextData->createOutHeight = dc->DisplayHeight();
            contextData->createQuality = dc->PerfQualityValue();
            ApplyVkCreateSize(*contextData, parameters);

            state.currentFeature.Withdraw(contextData->feature.get());
            if (failed)
                contextData->pendingBridges.emplace_back(std::move(contextData->feature));
            else
                contextData->feature.reset(); // vkDeviceWaitIdle succeeded on this live device
        }
        else
        {
            LOG_ERROR("can't find handle {0} in VkContexts!", handleId);

            state.newBackend = Upscaler::Reset;
            state.changeBackend[handleId] = false;

            ReleaseParameters(*contextData);
            contextData->changeBackendCounter = 0;

            return false;
        }

        return true;
    }

    if (contextData->changeBackendCounter == 2)
    {
        LOG_INFO("Creating new {} upscaler", UpscalerDisplayName(state.newBackend));

        contextData->feature.reset();
        if (!contextData->createParamsOwned)
            ApplyVkCreateSize(*contextData, parameters);

        if (!GetFeature(state.newBackend, handleId, contextData->createParams, &contextData->feature))
        {
            LOG_ERROR("Upscaler creation failed");
            ReleaseParameters(*contextData);
            contextData->changeBackendCounter = 0;
            state.changeBackend[handleId] = false;
            state.newBackend = Upscaler::Reset;
            return false;
        }

        return true;
    }

    if (contextData->changeBackendCounter == 3)
    {
        if (!contextData->createParamsOwned)
            ApplyVkCreateSize(*contextData, parameters);
        // next frame create context
        auto initResult = false;
        {
            ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
            initResult =
                contextData->feature->Init(instance, pd, device, cmdBuffer, gipa, gdpa, contextData->createParams);
        }

        contextData->changeBackendCounter = 0;
        ReleaseParameters(*contextData);

        if (!initResult || !contextData->feature->ModuleLoaded())
        {
            LOG_ERROR("init failed with {0} feature", UpscalerDisplayName(state.newBackend));

            if (contextData->feature->BridgeFailed())
            {
                state.newBackend = Upscaler::FSR22;
            }
            else if (state.newBackend == Upscaler::OpenSr)
            {
                state.newBackend = Upscaler::FSR22;
                ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "OpenSR could not start on Vulkan. Switched to FSR 2.2." });
            }
            else if (state.newBackend == Upscaler::OpenNrRr)
            {
                OpenNrRr::Block("it did not initialise");
                state.newBackend = Upscaler::FSR22;
                ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "OpenRR did not start, see the log" });
            }
            else if (state.newBackend != Upscaler::DLSSD)
            {
                if (cfg.VulkanUpscaler == Upscaler::DLSS || cfg.VulkanUpscaler == Upscaler::DLSS_on12)
                {
                    state.newBackend = Upscaler::XeSS;
                    ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "Falling back to XeSS" });
                }
                else
                {
                    state.newBackend = Upscaler::FSR21;
                    ImGui::InsertNotification({ ImGuiToastType::Warning, 10000, "Falling back to FSR 2.1.2" });
                }
            }
            else
            {
                // Retry DLSSD
                state.newBackend = Upscaler::DLSSD;
            }

            state.changeBackend[handleId] = true;

            return false;
        }
        else
        {
            LOG_INFO("init successful for {0}, upscaler changed", UpscalerDisplayName(state.newBackend));

            state.newBackend = Upscaler::Reset;
            state.changeBackend[handleId] = false;
        }
    }

    // if initial feature can't be inited
    state.currentFeature = contextData->feature.get();

    return true;
}
