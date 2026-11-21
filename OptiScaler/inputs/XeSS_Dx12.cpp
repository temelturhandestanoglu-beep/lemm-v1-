#include "pch.h"
#include "XeSS_Dx12.h"

#include "NVNGX_Parameter.h"

#include <proxies/XeSS_Proxy.h>
#include <proxies/NVNGX_Proxy.h>
#include "menu/menu_overlay_dx.h"

// A correction applies only when this very execute supplies all four textures.
static bool SameDevice(ID3D12DeviceChild* child, IUnknown* expected)
{
    Microsoft::WRL::ComPtr<IUnknown> owningDevice;
    return child && expected && SUCCEEDED(child->GetDevice(IID_PPV_ARGS(&owningDevice))) &&
           owningDevice.Get() == expected;
}

static bool Covers(const D3D12_RESOURCE_DESC& texture, xess_coord_t base, uint32_t width, uint32_t height)
{
    return texture.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && texture.DepthOrArraySize == 1 &&
           texture.SampleDesc.Count == 1 && width && height && uint64_t(base.x) + width <= texture.Width &&
           uint64_t(base.y) + height <= texture.Height;
}

// Restrict inference to common typed linear RGB(A) formats. Ambiguous views,
// including typeless and sRGB UAV layouts, use the game's declared MV mode.
static bool SupportedXeSSColor(DXGI_FORMAT format)
{
    switch (format)
    {
    case DXGI_FORMAT_R16G16B16A16_FLOAT:
    case DXGI_FORMAT_R32G32B32A32_FLOAT:
    case DXGI_FORMAT_R11G11B10_FLOAT:
    case DXGI_FORMAT_R10G10B10A2_UNORM:
    case DXGI_FORMAT_R8G8B8A8_UNORM:
        return true;
    default:
        return false;
    }
}

static bool SuppliedRenderMotion(const XeSSDx12Context& context, ID3D12GraphicsCommandList* list,
                                 const xess_d3d12_execute_params_t& frame)
{
    const auto output = context.init->outputResolution;
    if (!context.unreal || !Config::Instance()->correctUnrealXeSSMotion.load(std::memory_order_relaxed) ||
        frame.inputMotionVectorBase.x || frame.inputMotionVectorBase.y || frame.inputWidth >= output.x ||
        frame.inputHeight >= output.y || !frame.pDepthTexture || !frame.pVelocityTexture || !frame.pColorTexture ||
        !frame.pOutputTexture)
        return false;

    auto* device = context.deviceIdentity.Get();
    if (!SameDevice(list, device) || !SameDevice(frame.pDepthTexture, device) ||
        !SameDevice(frame.pVelocityTexture, device) || !SameDevice(frame.pColorTexture, device) ||
        !SameDevice(frame.pOutputTexture, device))
        return false;

    const auto velocity = frame.pVelocityTexture->GetDesc();
    const auto color = frame.pColorTexture->GetDesc();
    const auto depth = frame.pDepthTexture->GetDesc();
    const auto target = frame.pOutputTexture->GetDesc();
    if (frame.pColorTexture == frame.pOutputTexture ||
        ((color.Flags | velocity.Flags | depth.Flags) & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE) ||
        !(target.Flags & D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS) ||
        !SupportedXeSSColor(color.Format) || !SupportedXeSSColor(target.Format))
        return false;

    if ((velocity.Format != DXGI_FORMAT_R16G16_FLOAT && velocity.Format != DXGI_FORMAT_R32G32_FLOAT &&
         velocity.Format != DXGI_FORMAT_R16G16_SNORM) || velocity.Width != frame.inputWidth ||
        velocity.Height != frame.inputHeight || !Covers(velocity, {}, frame.inputWidth, frame.inputHeight))
        return false;

    switch (depth.Format)
    {
    case DXGI_FORMAT_R32_FLOAT:
    case DXGI_FORMAT_R32_TYPELESS:
    case DXGI_FORMAT_R24G8_TYPELESS:
    case DXGI_FORMAT_R16_UNORM:
    case DXGI_FORMAT_R16_TYPELESS:
        break;
    default:
        return false;
    }
    return Covers(depth, frame.inputDepthBase, frame.inputWidth, frame.inputHeight) &&
           Covers(color, frame.inputColorBase, frame.inputWidth, frame.inputHeight) &&
           Covers(target, frame.outputColorBase, output.x, output.y);
}

static bool ReleaseDLSSContext(XeSSDx12Context& context)
{
    if (context.feature && NVSDK_NGX_D3D12_ReleaseFeature(context.feature) != NVSDK_NGX_Result_Success)
        return false;
    context.feature = nullptr;
    return true;
}

static bool CreateDLSSContext(XeSSDx12Context& context, ID3D12GraphicsCommandList* commandList,
                              const xess_d3d12_execute_params_t* pExecParams, bool lowResMV)
{
    NVSDK_NGX_Handle* nvHandle = nullptr;
    auto params = context.params;
    auto initParams = &*context.init;

    UINT initFlags = 0;

    if ((initParams->initFlags & XESS_INIT_FLAG_LDR_INPUT_COLOR) == 0)
        initFlags |= NVSDK_NGX_DLSS_Feature_Flags_IsHDR;

    if (initParams->initFlags & XESS_INIT_FLAG_INVERTED_DEPTH)
        initFlags |= NVSDK_NGX_DLSS_Feature_Flags_DepthInverted;

    if (initParams->initFlags & XESS_INIT_FLAG_ENABLE_AUTOEXPOSURE)
        initFlags |= NVSDK_NGX_DLSS_Feature_Flags_AutoExposure;

    if (initParams->initFlags & XESS_INIT_FLAG_JITTERED_MV)
        initFlags |= NVSDK_NGX_DLSS_Feature_Flags_MVJittered;

    if (lowResMV)
        initFlags |= NVSDK_NGX_DLSS_Feature_Flags_MVLowRes;

    if (initParams->initFlags & XESS_INIT_FLAG_EXPOSURE_SCALE_TEXTURE)
        params->Set("XeSS.ExposureScaleTexture", 1);

    if (initParams->initFlags & XESS_INIT_FLAG_RESPONSIVE_PIXEL_MASK)
        params->Set("XeSS.ResponsivePixelMask", 1);

    params->Set(NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags, initFlags);

    params->Set(NVSDK_NGX_Parameter_Width, pExecParams->inputWidth);
    params->Set(NVSDK_NGX_Parameter_Height, pExecParams->inputHeight);
    params->Set(NVSDK_NGX_Parameter_OutWidth, initParams->outputResolution.x);
    params->Set(NVSDK_NGX_Parameter_OutHeight, initParams->outputResolution.y);

    switch (initParams->qualitySetting)
    {
    case XESS_QUALITY_SETTING_ULTRA_PERFORMANCE:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_UltraPerformance);
        break;

    case XESS_QUALITY_SETTING_PERFORMANCE:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_MaxQuality);
        break;

    case XESS_QUALITY_SETTING_BALANCED:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_Balanced);
        break;

    case XESS_QUALITY_SETTING_QUALITY:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_MaxQuality);
        break;

    case XESS_QUALITY_SETTING_ULTRA_QUALITY:
    case XESS_QUALITY_SETTING_ULTRA_QUALITY_PLUS:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_UltraQuality);
        break;

    case XESS_QUALITY_SETTING_AA:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_DLAA);
        break;

    default:
        params->Set(NVSDK_NGX_Parameter_PerfQualityValue, NVSDK_NGX_PerfQuality_Value_Balanced);
        break;
    }

    if (NVSDK_NGX_D3D12_CreateFeature(commandList, NVSDK_NGX_Feature_SuperSampling, params, &nvHandle) !=
        NVSDK_NGX_Result_Success || !nvHandle)
        return false;

    context.feature = nvHandle;
    context.featureLowResMV = lowResMV;

    return true;
}

xess_result_t hk_xessD3D12CreateContext(ID3D12Device* pDevice, xess_context_handle_t* phContext)
{
    LOG_DEBUG("");

    if (!phContext)
        return XESS_RESULT_ERROR_INVALID_ARGUMENT;
    *phContext = nullptr;
    if (pDevice == nullptr)
        return XESS_RESULT_ERROR_DEVICE;

    XeSSProviderCall provider;
    if (!provider)
        return XESS_RESULT_ERROR_OPERATION_IN_PROGRESS;

    if (!State::Instance().nvngxDx12Inited)
    {
        NVSDK_NGX_FeatureCommonInfo fcInfo {};

        auto exePath = Util::ExePath().remove_filename();

        auto nvResult = NVSDK_NGX_D3D12_Init_with_ProjectID(
            OPTI_GUID, NVSDK_NGX_ENGINE_TYPE_CUSTOM, OPTI_VERSION, exePath.c_str(), pDevice, &fcInfo,
            State::Instance().NVNGX_Version == 0 ? NVSDK_NGX_Version_API : State::Instance().NVNGX_Version);

        if (nvResult != NVSDK_NGX_Result_Success)
            return XESS_RESULT_ERROR_UNINITIALIZED;
    }

    auto context = std::make_shared<XeSSDx12Context>();
    // Some devices expose distinct interfaces on one controlling IUnknown.
    // Missing identity disables only the optional correction.
    pDevice->QueryInterface(IID_PPV_ARGS(&context->deviceIdentity));
    context->unreal = State::Instance().gameEngine == GameEngineType::Unreal;
    if (NVSDK_NGX_D3D12_GetCapabilityParameters(&context->params) != NVSDK_NGX_Result_Success || !context->params)
        return XESS_RESULT_ERROR_INVALID_ARGUMENT;

    const auto handle = NewXeSSHandle();
    RegisterXeSSDx12(handle, std::move(context));
    *phContext = handle;
    return XESS_RESULT_SUCCESS;
}

xess_result_t hk_xessD3D12BuildPipelines(xess_context_handle_t hContext, ID3D12PipelineLibrary* pPipelineLibrary,
                                         bool blocking, uint32_t initFlags)
{
    LOG_WARN("");
    return XeSSDx12Access(hContext).Status();
}

xess_result_t hk_xessD3D12Init(xess_context_handle_t hContext, const xess_d3d12_init_params_t* pInitParams)
{
    LOG_DEBUG("");

    if (!pInitParams)
        return XESS_RESULT_ERROR_INVALID_ARGUMENT;
    XeSSDx12Access context(hContext);
    if (auto status = context.Status(); status != XESS_RESULT_SUCCESS)
        return status;
    if (context->feature)
    {
        XeSSProviderCall provider;
        if (!provider)
            return XESS_RESULT_ERROR_OPERATION_IN_PROGRESS;
        if (!ReleaseDLSSContext(*context))
            return XESS_RESULT_ERROR_UNKNOWN;
    }
    context->init = *pInitParams;
    return XESS_RESULT_SUCCESS;
}

xess_result_t hk_xessD3D12Execute(xess_context_handle_t hContext, ID3D12GraphicsCommandList* pCommandList,
                                  const xess_d3d12_execute_params_t* pExecParams)
{
    LOG_DEBUG("");

    if (!pCommandList || !pExecParams)
        return XESS_RESULT_ERROR_INVALID_ARGUMENT;
    XeSSDx12Access context(hContext);
    if (auto status = context.Status(); status != XESS_RESULT_SUCCESS)
        return status;
    if (!context->init)
        return XESS_RESULT_ERROR_UNINITIALIZED;

    XeSSProviderCall provider;
    if (!provider)
        return XESS_RESULT_ERROR_OPERATION_IN_PROGRESS;
    auto initParams = &*context->init;
    const bool lowResMV = !(initParams->initFlags & XESS_INIT_FLAG_HIGH_RES_MV) ||
                          SuppliedRenderMotion(*context, pCommandList, *pExecParams);
    if (context->feature && context->featureLowResMV != lowResMV && !ReleaseDLSSContext(*context))
        return XESS_RESULT_ERROR_UNKNOWN;
    if (!context->feature && !CreateDLSSContext(*context, pCommandList, pExecParams, lowResMV))
        return XESS_RESULT_ERROR_UNKNOWN;

    auto* params = context->params;
    auto* handle = context->feature;
    const float scaleX = context->motion.x;
    const float scaleY = context->motion.y;
    if (initParams->initFlags & XESS_INIT_FLAG_USE_NDC_VELOCITY)
    {
        const auto width = lowResMV ? pExecParams->inputWidth : initParams->outputResolution.x;
        const auto height = lowResMV ? pExecParams->inputHeight : initParams->outputResolution.y;
        // Preserve the original NGX parameter type and conversion precision.
        params->Set(NVSDK_NGX_Parameter_MV_Scale_X, width * 0.5 * scaleX);
        params->Set(NVSDK_NGX_Parameter_MV_Scale_Y, height * -0.5 * scaleY);
    }
    else
    {
        params->Set(NVSDK_NGX_Parameter_MV_Scale_X, scaleX);
        params->Set(NVSDK_NGX_Parameter_MV_Scale_Y, scaleY);
    }

    const auto jitter = context->jitter.value_or(Scale { 1.0f, 1.0f });
    params->Set(NVSDK_NGX_Parameter_Jitter_Offset_X, pExecParams->jitterOffsetX * jitter.x);
    params->Set(NVSDK_NGX_Parameter_Jitter_Offset_Y, pExecParams->jitterOffsetY * jitter.y);
    params->Set(NVSDK_NGX_Parameter_DLSS_Exposure_Scale, pExecParams->exposureScale);
    params->Set(NVSDK_NGX_Parameter_Reset, pExecParams->resetHistory);
    params->Set(NVSDK_NGX_Parameter_Width, pExecParams->inputWidth);
    params->Set(NVSDK_NGX_Parameter_Height, pExecParams->inputHeight);
    params->Set(NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width, pExecParams->inputWidth);
    params->Set(NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height, pExecParams->inputHeight);
    params->Set(NVSDK_NGX_Parameter_Depth, pExecParams->pDepthTexture);
    params->Set(NVSDK_NGX_Parameter_ExposureTexture, pExecParams->pExposureScaleTexture);

    if (feature_version { XeSSProxy::Version().major, XeSSProxy::Version().minor, XeSSProxy::Version().patch } <
        feature_version { 2, 0, 1 })
        params->Set(NVSDK_NGX_Parameter_DLSS_Input_Bias_Current_Color_Mask, pExecParams->pResponsivePixelMaskTexture);
    else
        params->Set("FSR.reactive", pExecParams->pResponsivePixelMaskTexture);

    params->Set(NVSDK_NGX_Parameter_Color, pExecParams->pColorTexture);
    params->Set(NVSDK_NGX_Parameter_MotionVectors, pExecParams->pVelocityTexture);
    params->Set(NVSDK_NGX_Parameter_Output, pExecParams->pOutputTexture);

    params->Set(NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X, pExecParams->inputColorBase.x);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_Y, pExecParams->inputColorBase.y);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X, pExecParams->inputDepthBase.x);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y, pExecParams->inputDepthBase.y);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X, pExecParams->inputMotionVectorBase.x);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y, pExecParams->inputMotionVectorBase.y);
    params->Set(NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_X, pExecParams->outputColorBase.x);
    params->Set(NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y, pExecParams->outputColorBase.y);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_Bias_Current_Color_SubrectBase_X,
                pExecParams->inputResponsiveMaskBase.x);
    params->Set(NVSDK_NGX_Parameter_DLSS_Input_Bias_Current_Color_SubrectBase_Y,
                pExecParams->inputResponsiveMaskBase.y);

    State::Instance().setInputApiName = ApiUpscalerInput::XeSS_DX12;

    if (NVSDK_NGX_D3D12_EvaluateFeature(pCommandList, handle, params, nullptr) == NVSDK_NGX_Result_Success)
        return XESS_RESULT_SUCCESS;

    return XESS_RESULT_ERROR_UNKNOWN;
}

xess_result_t hk_xessD3D12GetInitParams(xess_context_handle_t hContext, xess_d3d12_init_params_t* pInitParams)
{
    LOG_DEBUG("");

    if (!pInitParams)
        return XESS_RESULT_ERROR_INVALID_ARGUMENT;
    XeSSDx12Access context(hContext);
    if (auto status = context.Status(); status != XESS_RESULT_SUCCESS)
        return status;
    if (!context->init)
        return XESS_RESULT_ERROR_UNINITIALIZED;
    *pInitParams = *context->init;
    return XESS_RESULT_SUCCESS;
}

xess_result_t DestroyXeSSDx12(xess_context_handle_t handle, XeSSDx12Access& context)
{
    if (auto status = context.Status(true); status != XESS_RESULT_SUCCESS)
        return status;
    XeSSProviderCall provider;
    if (!provider)
        return XESS_RESULT_ERROR_OPERATION_IN_PROGRESS;
    if (!ReleaseDLSSContext(*context))
        return XESS_RESULT_ERROR_UNKNOWN;
    // Feature destruction succeeded. Only parameter cleanup may be retried.
    context->closing = true;
    // The public NGX destroy entry also resets active FG HUD counters for the whole game.
    // This internal capability table belongs solely to the XeSS context.
    if (!TryDestroyNGXParameters(context->params, NVNGXProxy::D3D12_DestroyParameters()))
        return XESS_RESULT_ERROR_UNKNOWN;
    context->params = nullptr;
    EraseXeSSDx12(handle);
    return XESS_RESULT_SUCCESS;
}

xess_result_t hk_xessD3D12GetResourcesToDump(xess_context_handle_t hContext,
                                             xess_resources_to_dump_t** pResourcesToDump)
{
    LOG_DEBUG("");
    return XeSSDx12Access(hContext).Status();
}

xess_result_t hk_xessD3D12GetProfilingData(xess_context_handle_t hContext, xess_profiling_data_t** pProfilingData)
{
    LOG_DEBUG("");
    return XeSSDx12Access(hContext).Status();
}
