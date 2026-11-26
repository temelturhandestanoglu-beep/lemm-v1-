#include "pch.h"
#include "Nvngx_DllProxy.h"

#include <misc/DeferredRelease.h>

void Nvngx_DllProxy::QueryReportedParameters(API api)
{
    reportedMaxFakeFrames = 0;

    // Do not Reset this table: that populates OptiScaler defaults and re-enters provider selection.
    NVNGX_Parameters params(api, false);
    auto result = NVSDK_NGX_Result_Fail;

    if (api == API::DX12 && isDx12Available() && _DLSSG_D3D12_PopulateParameters_Impl)
        result = _DLSSG_D3D12_PopulateParameters_Impl(&params);
    else if (api == API::Vulkan && isVulkanAvailable() && _DLSSG_VULKAN_PopulateParameters_Impl)
        result = _DLSSG_VULKAN_PopulateParameters_Impl(&params);

    int countMax = 0;
    if (result == NVSDK_NGX_Result_Success &&
        params.Get("DLSSG.MultiFrameCountMax", &countMax) == NVSDK_NGX_Result_Success && countMax > 0)
        reportedMaxFakeFrames = countMax;

    LOG_INFO("Custom DLSSG reported capacity: api={} generatedFrames={} queried={}", static_cast<int>(api),
             reportedMaxFakeFrames > 0 ? reportedMaxFakeFrames : 1, reportedMaxFakeFrames > 0);
}

NVSDK_NGX_Result Nvngx_DllProxy::OnInitResult(API api, NVSDK_NGX_Result result)
{
    // Existing providers retain their own capability policy and initialization side effects.
    if (getType() == FGNvngxReplacement::Custom)
    {
        reportedMaxFakeFrames = 0;
        if (result == NVSDK_NGX_Result_Success)
            QueryReportedParameters(api);
    }
    return result;
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_Init(unsigned long long InApplicationId, const wchar_t* InApplicationDataPath,
                                            ID3D12Device* InDevice, const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo,
                                            NVSDK_NGX_Version InSDKVersion)
{
    auto result = NVSDK_NGX_Result_Fail;
    if (isDx12Available())
    {
        if (_DLSSG_D3D12_Init)
            result = _DLSSG_D3D12_Init(InApplicationId, InApplicationDataPath, InDevice, InFeatureInfo, InSDKVersion);
        else if (_DLSSG_D3D12_Init_Ext)
            result = _DLSSG_D3D12_Init_Ext(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion, InFeatureInfo);
    }
    return OnInitResult(API::DX12, result);
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_Init_Ext(unsigned long long InApplicationId,
                                                const wchar_t* InApplicationDataPath, ID3D12Device* InDevice,
                                                NVSDK_NGX_Version InSDKVersion,
                                                const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    auto result = NVSDK_NGX_Result_Fail;
    if (isDx12Available())
    {
        if (_DLSSG_D3D12_Init_Ext)
            result = _DLSSG_D3D12_Init_Ext(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion, InFeatureInfo);
        else if (_DLSSG_D3D12_Init)
            result = _DLSSG_D3D12_Init(InApplicationId, InApplicationDataPath, InDevice, InFeatureInfo, InSDKVersion);
    }
    return OnInitResult(API::DX12, result);
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_Shutdown()
{
    if (isDx12Available() && _DLSSG_D3D12_Shutdown)
        return _DLSSG_D3D12_Shutdown();
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_Shutdown1(ID3D12Device* InDevice)
{
    if (isDx12Available() && _DLSSG_D3D12_Shutdown1)
        return _DLSSG_D3D12_Shutdown1(InDevice);
    return D3D12_Shutdown();
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_GetScratchBufferSize(NVSDK_NGX_Feature InFeatureId,
                                                            const NVSDK_NGX_Parameter* InParameters,
                                                            size_t* OutSizeInBytes)
{
    if (isDx12Available() && _DLSSG_D3D12_GetScratchBufferSize)
        return _DLSSG_D3D12_GetScratchBufferSize(InFeatureId, InParameters, OutSizeInBytes);
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_CreateFeature(ID3D12GraphicsCommandList* InCmdList,
                                                     NVSDK_NGX_Feature InFeatureID, NVSDK_NGX_Parameter* InParameters,
                                                     NVSDK_NGX_Handle** OutHandle)
{
    if (isDx12Available() && _DLSSG_D3D12_CreateFeature)
    {
        return _DLSSG_D3D12_CreateFeature(InCmdList, InFeatureID, InParameters, OutHandle);
    }
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_ReleaseFeature(NVSDK_NGX_Handle* InHandle)
{
    if (isDx12Available() && _DLSSG_D3D12_ReleaseFeature)
    {
        const auto result=_DLSSG_D3D12_ReleaseFeature(InHandle);
        if(result==NVSDK_NGX_Result_Success)
        {
            GpuCopyRetirement103::Retire(depthCopy[0]);
            GpuCopyRetirement103::Retire(depthCopy[1]);
        }
        return result;
    }
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result
Nvngx_DllProxy::D3D12_GetFeatureRequirements(IDXGIAdapter* Adapter,
                                             const NVSDK_NGX_FeatureDiscoveryInfo* FeatureDiscoveryInfo,
                                             NVSDK_NGX_FeatureRequirement* OutSupported)
{
    if (isDx12Available() && _DLSSG_D3D12_GetFeatureRequirements)
        return _DLSSG_D3D12_GetFeatureRequirements(Adapter, FeatureDiscoveryInfo, OutSupported);
    return NVSDK_NGX_Result_Fail;
}

static bool CreateBufferResource(ID3D12Device* device, ID3D12Resource* source, D3D12_RESOURCE_STATES initialState,
                                 ID3D12Resource** target)
{
    if (device == nullptr || source == nullptr || target == nullptr)
        return false;

    auto inDesc = source->GetDesc();

    if (*target != nullptr)
    {
        auto bufDesc = (*target)->GetDesc();

        if (bufDesc.Width == inDesc.Width && bufDesc.Height == inDesc.Height && bufDesc.Format == inDesc.Format &&
            bufDesc.Flags == inDesc.Flags)
            return true;
    }

    D3D12_HEAP_PROPERTIES heapProperties;
    D3D12_HEAP_FLAGS heapFlags;

    HRESULT hr = source->GetHeapProperties(&heapProperties, &heapFlags);

    if (hr != S_OK)
    {
        LOG_ERROR("GetHeapProperties result: {:X}", (UINT64) hr);
        return false;
    }

    ID3D12Resource* replacement=nullptr;
    GpuCopyRetirement103::Replacement ownership(*target,device,inDesc);
    if(!ownership)return false;
    hr = device->CreateCommittedResource(&heapProperties, D3D12_HEAP_FLAG_NONE, &inDesc, initialState, nullptr,
                                         IID_PPV_ARGS(&replacement));

    if (hr != S_OK)
    {
        LOG_ERROR("CreateCommittedResource result: {:X}", (UINT64) hr);
        return false;
    }
    if(!ownership.Publish(*target,replacement))
    {replacement->Release();return false;}

    LOG_DEBUG("Created new one: {}x{}", inDesc.Width, inDesc.Height);

    return true;
}

static void ResourceBarrier(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* resource,
                            D3D12_RESOURCE_STATES beforeState, D3D12_RESOURCE_STATES afterState)
{
    if (beforeState == afterState)
        return;

    D3D12_RESOURCE_BARRIER barrier = {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition.pResource = resource;
    barrier.Transition.StateBefore = beforeState;
    barrier.Transition.StateAfter = afterState;
    barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    cmdList->ResourceBarrier(1, &barrier);
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_EvaluateFeature(ID3D12GraphicsCommandList* InCmdList,
                                                       const NVSDK_NGX_Handle* InFeatureHandle,
                                                       NVSDK_NGX_Parameter* InParameters,
                                                       PFN_NVSDK_NGX_ProgressCallback InCallback)
{
    if (isDx12Available() && _DLSSG_D3D12_EvaluateFeature)
    {
        // Frees deferred objects even when presents aren't hooked
        DeferredRelease::Collect();

        // Make a copy of the depth going to the frame generator
        // Fixes an issue with the depth being corrupted on AMD under Windows
        ID3D12Resource* dlssgDepth = nullptr;

        if (Config::Instance()->NvngxFGMakeDepthCopy.value_or_default())
            InParameters->Get("DLSSG.Depth", &dlssgDepth);

        if (dlssgDepth)
        {
            static size_t count = 0;
            const size_t index = count % 2;

            // Nukem's is expecting D3D12_RESOURCE_STATE_COPY_DEST
            const bool copyReady=CreateBufferResource(State::Instance().currentD3D12Device, dlssgDepth,
                D3D12_RESOURCE_STATE_COPY_DEST,&depthCopy[index]);
            if(!copyReady)return NVSDK_NGX_Result_Fail;

            if (copyReady && depthCopy[index])
            {
                ResourceBarrier(InCmdList, dlssgDepth, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                                D3D12_RESOURCE_STATE_COPY_SOURCE);

                InCmdList->CopyResource(depthCopy[index], dlssgDepth);

                ResourceBarrier(InCmdList, dlssgDepth, D3D12_RESOURCE_STATE_COPY_SOURCE,
                                D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);

                // cast to make sure it's void*, otherwise dlssg cries
                InParameters->Set("DLSSG.Depth", (void*) depthCopy[index]);
            }

            count++;
        }
        else if (!Config::Instance()->NvngxFGMakeDepthCopy.value_or_default())
        {
            GpuCopyRetirement103::Retire(depthCopy[0]);
            GpuCopyRetirement103::Retire(depthCopy[1]);
        }

        bool showDebug = Config::Instance()->NvngxFGShowDebug.value_or_default();
        uint32_t flags = Config::Instance()->NvngxFGDispatchFlags.value_or_default();

        InParameters->Set("DLSSG.ShowDebug", showDebug);
        InParameters->Set("DLSSG.DispatchFlags", flags);

        const auto result = _DLSSG_D3D12_EvaluateFeature(InCmdList, InFeatureHandle, InParameters, InCallback);
        static thread_local int lastCount = -1;
        static thread_local NVSDK_NGX_Result lastResult = NVSDK_NGX_Result_Fail;
        int count = 0;
        InParameters->Get("DLSSG.MultiFrameCount", &count);
        if (count != lastCount || result != lastResult)
        {
            LOG_INFO("DLSSG replacement evaluate: multiFrameCountParameter={} result={:X}", count,
                     static_cast<unsigned>(result));
            lastCount = count;
            lastResult = result;
        }
        return result;
    }

    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::D3D12_PopulateParameters_Impl(NVSDK_NGX_Parameter* InParameters)
{
    if (isDx12Available() && _DLSSG_D3D12_PopulateParameters_Impl)
        return _DLSSG_D3D12_PopulateParameters_Impl(InParameters);
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_Init(unsigned long long InApplicationId, const wchar_t* InApplicationDataPath,
                                             VkInstance InInstance, VkPhysicalDevice InPD, VkDevice InDevice,
                                             PFN_vkGetInstanceProcAddr InGIPA, PFN_vkGetDeviceProcAddr InGDPA,
                                             const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo,
                                             NVSDK_NGX_Version InSDKVersion)
{
    auto result = NVSDK_NGX_Result_Fail;
    if (isVulkanAvailable())
    {
        if (_DLSSG_VULKAN_Init)
            result = _DLSSG_VULKAN_Init(InApplicationId, InApplicationDataPath, InInstance, InPD, InDevice, InGIPA,
                                        InGDPA, InFeatureInfo, InSDKVersion);
        else if (_DLSSG_VULKAN_Init_Ext2)
            result = _DLSSG_VULKAN_Init_Ext2(InApplicationId, InApplicationDataPath, InInstance, InPD, InDevice,
                                             InGIPA, InGDPA, InSDKVersion, InFeatureInfo);
        else if (_DLSSG_VULKAN_Init_Ext && !InGIPA && !InGDPA)
            result = _DLSSG_VULKAN_Init_Ext(InApplicationId, InApplicationDataPath, InInstance, InPD, InDevice,
                                            InSDKVersion, InFeatureInfo);
    }
    return OnInitResult(API::Vulkan, result);
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_Init_Ext(unsigned long long InApplicationId,
                                                 const wchar_t* InApplicationDataPath, VkInstance InInstance,
                                                 VkPhysicalDevice InPD, VkDevice InDevice,
                                                 NVSDK_NGX_Version InSDKVersion,
                                                 const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_Init_Ext)
        return OnInitResult(API::Vulkan, _DLSSG_VULKAN_Init_Ext(InApplicationId, InApplicationDataPath, InInstance,
                                                               InPD, InDevice, InSDKVersion, InFeatureInfo));
    return VULKAN_Init(InApplicationId, InApplicationDataPath, InInstance, InPD, InDevice, nullptr, nullptr,
                       InFeatureInfo, InSDKVersion);
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_Init_Ext2(unsigned long long InApplicationId,
                                                  const wchar_t* InApplicationDataPath, VkInstance InInstance,
                                                  VkPhysicalDevice InPD, VkDevice InDevice,
                                                  PFN_vkGetInstanceProcAddr InGIPA, PFN_vkGetDeviceProcAddr InGDPA,
                                                  NVSDK_NGX_Version InSDKVersion,
                                                  const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_Init_Ext2)
        return OnInitResult(API::Vulkan, _DLSSG_VULKAN_Init_Ext2(InApplicationId, InApplicationDataPath, InInstance,
                                                                InPD, InDevice, InGIPA, InGDPA, InSDKVersion,
                                                                InFeatureInfo));
    return VULKAN_Init(InApplicationId, InApplicationDataPath, InInstance, InPD, InDevice, InGIPA, InGDPA,
                       InFeatureInfo, InSDKVersion);
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_Shutdown()
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_Shutdown)
        return _DLSSG_VULKAN_Shutdown();
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_Shutdown1(VkDevice InDevice)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_Shutdown1)
        return _DLSSG_VULKAN_Shutdown1(InDevice);
    return VULKAN_Shutdown();
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_GetScratchBufferSize(NVSDK_NGX_Feature InFeatureId,
                                                             const NVSDK_NGX_Parameter* InParameters,
                                                             size_t* OutSizeInBytes)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_GetScratchBufferSize)
        return _DLSSG_VULKAN_GetScratchBufferSize(InFeatureId, InParameters, OutSizeInBytes);
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_CreateFeature(VkCommandBuffer InCmdBuffer, NVSDK_NGX_Feature InFeatureID,
                                                      NVSDK_NGX_Parameter* InParameters, NVSDK_NGX_Handle** OutHandle)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_CreateFeature)
    {
        return _DLSSG_VULKAN_CreateFeature(InCmdBuffer, InFeatureID, InParameters, OutHandle);
    }
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_CreateFeature1(VkDevice InDevice, VkCommandBuffer InCmdList,
                                                       NVSDK_NGX_Feature InFeatureID, NVSDK_NGX_Parameter* InParameters,
                                                       NVSDK_NGX_Handle** OutHandle)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_CreateFeature1)
    {
        return _DLSSG_VULKAN_CreateFeature1(InDevice, InCmdList, InFeatureID, InParameters, OutHandle);
    }
    return VULKAN_CreateFeature(InCmdList, InFeatureID, InParameters, OutHandle);
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_ReleaseFeature(NVSDK_NGX_Handle* InHandle)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_ReleaseFeature)
    {
        return _DLSSG_VULKAN_ReleaseFeature(InHandle);
    }
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result
Nvngx_DllProxy::VULKAN_GetFeatureRequirements(const VkInstance Instance, const VkPhysicalDevice PhysicalDevice,
                                              const NVSDK_NGX_FeatureDiscoveryInfo* FeatureDiscoveryInfo,
                                              NVSDK_NGX_FeatureRequirement* OutSupported)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_GetFeatureRequirements)
        return _DLSSG_VULKAN_GetFeatureRequirements(Instance, PhysicalDevice, FeatureDiscoveryInfo, OutSupported);
    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_EvaluateFeature(VkCommandBuffer InCmdList,
                                                        const NVSDK_NGX_Handle* InFeatureHandle,
                                                        NVSDK_NGX_Parameter* InParameters,
                                                        PFN_NVSDK_NGX_ProgressCallback InCallback)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_EvaluateFeature)
    {
        return _DLSSG_VULKAN_EvaluateFeature(InCmdList, InFeatureHandle, InParameters, InCallback);
    }

    return NVSDK_NGX_Result_Fail;
}

NVSDK_NGX_Result Nvngx_DllProxy::VULKAN_PopulateParameters_Impl(NVSDK_NGX_Parameter* InParameters)
{
    if (isVulkanAvailable() && _DLSSG_VULKAN_PopulateParameters_Impl)
        return _DLSSG_VULKAN_PopulateParameters_Impl(InParameters);
    return NVSDK_NGX_Result_Fail;
}
