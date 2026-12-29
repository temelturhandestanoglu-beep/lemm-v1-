#include "pch.h"
#include <framegen/CameraProjection.h>
#include "Nvngx_FFX.h"

#include <NVNGX_Parameter.h>

#include "proxies/NVNGX_Proxy.h"
#include "proxies/Ntdll_Proxy.h"
#include <proxies/FfxApi_Proxy.h>
#include <numbers>
#include <misc/IdentifyGpu.h>

using Microsoft::WRL::ComPtr;

bool Nvngx_FFX::Init()
{
    if (inited)
        return true;

    constexpr bool sendNotification = false;
    if (!FfxApiProxy::IsFGReady(sendNotification))
        FfxApiProxy::InitFfxDx12();

    if (!FfxApiProxy::IsFGReady())
    {
        LOG_ERROR("Couldn't get FG ready");
        return false;
    }

    inited = true;

    LOG_INFO("Nvngx FFX initialized");

    return inited;
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_Init(unsigned long long InApplicationId, const wchar_t* InApplicationDataPath,
                                       ID3D12Device* InDevice, const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo,
                                       NVSDK_NGX_Version InSDKVersion)
{
    return D3D12_Init_Ext(InApplicationId, InApplicationDataPath, InDevice, InSDKVersion, InFeatureInfo);
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_Init_Ext(unsigned long long InApplicationId, const wchar_t* InApplicationDataPath,
                                           ID3D12Device* InDevice, NVSDK_NGX_Version InSDKVersion,
                                           const NVSDK_NGX_FeatureCommonInfo* InFeatureInfo)
{
    if (!Init())
        return NVSDK_NGX_Result_Fail;

    initDevice = InDevice;

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_Shutdown() { return D3D12_Shutdown1(nullptr); }

NVSDK_NGX_Result Nvngx_FFX::D3D12_Shutdown1(ID3D12Device* InDevice) { return NVSDK_NGX_Result_Success; }

NVSDK_NGX_Result Nvngx_FFX::D3D12_GetScratchBufferSize(NVSDK_NGX_Feature InFeatureId,
                                                       const NVSDK_NGX_Parameter* InParameters, size_t* OutSizeInBytes)
{
    if (!OutSizeInBytes)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    *OutSizeInBytes = 0;

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_CreateFeature(ID3D12GraphicsCommandList* InCmdList, NVSDK_NGX_Feature InFeatureID,
                                                NVSDK_NGX_Parameter* InParameters, NVSDK_NGX_Handle** OutHandle)
{
    Nvngx_FFX_Handle** OutOurHandle = (Nvngx_FFX_Handle**) OutHandle;

    if (!Init())
        return NVSDK_NGX_Result_Fail;

    if (!OutOurHandle || !InParameters)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    if (InFeatureID != NVSDK_NGX_Feature_FrameGeneration)
        return NVSDK_NGX_Result_FAIL_FeatureNotSupported;

    ID3D12Device* pDevice = nullptr;

    if (InCmdList->GetDevice(IID_PPV_ARGS(&pDevice)) != S_OK)
        return NVSDK_NGX_Result_FAIL_PlatformError;

    // Can't create FFX context yet, missing data
    *OutOurHandle = new Nvngx_FFX_Handle(lastIdCreated++, nullptr, pDevice);

    InParameters->Get("Width", &(*OutOurHandle)->swapchainWidth);
    InParameters->Get("Height", &(*OutOurHandle)->swapchainHeight);

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_ReleaseFeature(NVSDK_NGX_Handle* InHandle)
{
    Nvngx_FFX_Handle* InOurHandle = (Nvngx_FFX_Handle*) InHandle;

    if (!InOurHandle)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    InOurHandle->device->Release();
    delete InOurHandle; // destroys FFX context automatically

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_GetFeatureRequirements(IDXGIAdapter* Adapter,
                                                         const NVSDK_NGX_FeatureDiscoveryInfo* FeatureDiscoveryInfo,
                                                         NVSDK_NGX_FeatureRequirement* OutSupported)
{
    if (!OutSupported)
        return NVSDK_NGX_Result_Fail;

    OutSupported->FeatureSupported = NVSDK_NGX_FeatureSupportResult_Supported;
    OutSupported->MinHWArchitecture = 0x0;
    strcpy_s(OutSupported->MinOSVersion, "10.0.0");

    return NVSDK_NGX_Result_Success;
}

static void fgLogCallback(uint32_t type, const wchar_t* message)
{
    auto message_str = wstring_to_string(std::wstring(message));

    if (type == FFX_API_MESSAGE_TYPE_ERROR)
        spdlog::error("FFX FG Callback: {}", message_str);
    else if (type == FFX_API_MESSAGE_TYPE_WARNING)
        spdlog::warn("FFX FG Callback: {}", message_str);
}

static D3D12_RESOURCE_STATES GetD3D12State(FfxApiResourceState state)
{
    switch (state)
    {
    case FFX_API_RESOURCE_STATE_COMMON:
        return D3D12_RESOURCE_STATE_COMMON;
    case FFX_API_RESOURCE_STATE_UNORDERED_ACCESS:
        return D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    case FFX_API_RESOURCE_STATE_COMPUTE_READ:
        return D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    case FFX_API_RESOURCE_STATE_PIXEL_READ:
        return D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    case FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ:
        return (D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
    case FFX_API_RESOURCE_STATE_COPY_SRC:
        return D3D12_RESOURCE_STATE_COPY_SOURCE;
    case FFX_API_RESOURCE_STATE_COPY_DEST:
        return D3D12_RESOURCE_STATE_COPY_DEST;
    case FFX_API_RESOURCE_STATE_GENERIC_READ:
        return D3D12_RESOURCE_STATE_GENERIC_READ;
    case FFX_API_RESOURCE_STATE_INDIRECT_ARGUMENT:
        return D3D12_RESOURCE_STATE_INDIRECT_ARGUMENT;
    case FFX_API_RESOURCE_STATE_RENDER_TARGET:
        return D3D12_RESOURCE_STATE_RENDER_TARGET;
    default:
        return D3D12_RESOURCE_STATE_COMMON;
    }
}

static void CopyTexture(ID3D12GraphicsCommandList* CommandList, const FfxApiResource* Destination,
                        const FfxApiResource* Source)
{
    if (Destination->resource == Source->resource ||
        Destination->description.width != Source->description.width ||
        Destination->description.height != Source->description.height)
        return;

    const auto cmdList12 = reinterpret_cast<ID3D12GraphicsCommandList*>(CommandList);

    D3D12_RESOURCE_BARRIER barriers[2] = {};
    barriers[0].Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barriers[0].Flags = D3D12_RESOURCE_BARRIER_FLAG_NONE;
    barriers[0].Transition.pResource = static_cast<ID3D12Resource*>(Destination->resource); // Destination
    barriers[0].Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    barriers[0].Transition.StateBefore = GetD3D12State((FfxApiResourceState) Destination->state);
    barriers[0].Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_DEST;

    barriers[1] = barriers[0];
    barriers[1].Transition.pResource = static_cast<ID3D12Resource*>(Source->resource); // Source
    barriers[1].Transition.StateBefore = GetD3D12State((FfxApiResourceState) Source->state);
    barriers[1].Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;

    cmdList12->ResourceBarrier(2, barriers);
    cmdList12->CopyResource(barriers[0].Transition.pResource, barriers[1].Transition.pResource);
    std::swap(barriers[0].Transition.StateBefore, barriers[0].Transition.StateAfter);
    std::swap(barriers[1].Transition.StateBefore, barriers[1].Transition.StateAfter);
    cmdList12->ResourceBarrier(2, barriers);
}

// Implementation used as baseline
// https://github.com/Nukem9/dlssg-to-fsr3/blob/0e253f63c3c66ee7582406bfa3dec698df7ab2c1/source/maindll/FFFrameInterpolator.cpp
bool QueryHDRLuminanceRange(NVSDK_NGX_Parameter* InParameters, Nvngx_FFX_Handle* handle)
{
    if (handle->hdrRangeSet)
        return true;

    // Microsoft DirectX 12 HDR sample
    // https://github.com/microsoft/DirectX-Graphics-Samples/blob/b5f92e2251ee83db4d4c795b3cba5d470c52eaf8/Samples/Desktop/D3D12HDR/src/D3D12HDR.cpp#L1064
    ComPtr<IDXGIFactory1> factory;
    ComPtr<IDXGIOutput> output = nullptr;

    if (CreateDXGIFactory1(IID_PPV_ARGS(&factory)) == S_OK)
    {
        ComPtr<IDXGIAdapter> adapter;
        IdentifyGpu::getHardwareAdapter(factory.Get(), adapter.GetAddressOf(), D3D_FEATURE_LEVEL_12_0);

        // Then check the first HDR-capable output
        for (uint32_t j = 0; adapter->EnumOutputs(j, &output) == S_OK; j++)
        {
            if (IDXGIOutput6* output6; output->QueryInterface(IID_PPV_ARGS(&output6)) == S_OK)
            {
                DXGI_OUTPUT_DESC1 outputDesc = {};
                output6->GetDesc1(&outputDesc);
                output6->Release();

                if (outputDesc.ColorSpace == DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020 && !handle->hdrRangeSet)
                {
                    handle->hdrMinLuminance = outputDesc.MinLuminance;
                    handle->hdrMaxLuminance = outputDesc.MaxLuminance;
                    handle->hdrRangeSet = true;
                }
            }
        }
    }

    // Keep using hardcoded defaults even if we didn't find a valid output
    handle->hdrRangeSet = true;

    LOG_INFO("Using assumed HDR luminance range: {} to {} nits", handle->hdrMinLuminance, handle->hdrMaxLuminance);

    return true;
}

// DX12 region conversion derived from optiscaler/OptiScaler 2111acff (GPL-3.0).
static int FormatPrecisionGroup(uint32_t format)
{
    switch (format)
    {
    case FFX_API_SURFACE_FORMAT_R32G32B32A32_TYPELESS:
    case FFX_API_SURFACE_FORMAT_R32G32B32A32_FLOAT:
    case FFX_API_SURFACE_FORMAT_R32G32B32_FLOAT:
        return 0;
    case FFX_API_SURFACE_FORMAT_R16G16B16A16_TYPELESS:
    case FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT:
        return 1;
    case FFX_API_SURFACE_FORMAT_R8G8B8A8_TYPELESS:
    case FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM:
    case FFX_API_SURFACE_FORMAT_B8G8R8A8_TYPELESS:
    case FFX_API_SURFACE_FORMAT_B8G8R8A8_UNORM:
        return 2;
    case FFX_API_SURFACE_FORMAT_R8G8B8A8_SNORM:
        return 3;
    case FFX_API_SURFACE_FORMAT_R8G8B8A8_SRGB:
    case FFX_API_SURFACE_FORMAT_B8G8R8A8_SRGB:
        return 4;
    case FFX_API_SURFACE_FORMAT_R11G11B10_FLOAT:
        return 5;
    case FFX_API_SURFACE_FORMAT_R10G10B10A2_TYPELESS:
    case FFX_API_SURFACE_FORMAT_R10G10B10A2_UNORM:
        return 6;
    case FFX_API_SURFACE_FORMAT_R9G9B9E5_SHAREDEXP:
        return 7;
    default:
        return -1;
    }
}

static FfxApiResource GetResourceDx12(NVSDK_NGX_Parameter* InParameters, const char* name, uint32_t state)
{
    ID3D12Resource* resource = nullptr;
    InParameters->Get(name, &resource);
    return ffxApiGetResourceDX12(resource, state);
}

static DXGI_FORMAT GetConvertFormatDx12(uint32_t format)
{
    switch (format)
    {
    case FFX_API_SURFACE_FORMAT_R32G32B32A32_FLOAT:
        return DXGI_FORMAT_R32G32B32A32_FLOAT;
    case FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT:
        return DXGI_FORMAT_R16G16B16A16_FLOAT;
    case FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM:
        return DXGI_FORMAT_R8G8B8A8_UNORM;
    case FFX_API_SURFACE_FORMAT_R11G11B10_FLOAT:
        return DXGI_FORMAT_R11G11B10_FLOAT;
    case FFX_API_SURFACE_FORMAT_R10G10B10A2_UNORM:
        return DXGI_FORMAT_R10G10B10A2_UNORM;
    case FFX_API_SURFACE_FORMAT_R16G16_FLOAT:
        return DXGI_FORMAT_R16G16_FLOAT;
    case FFX_API_SURFACE_FORMAT_R32_FLOAT:
        return DXGI_FORMAT_R32_FLOAT;
    default:
        return DXGI_FORMAT_UNKNOWN;
    }
}

static const char* ConvertNames[] = { "NvngxFFX_Depth", "NvngxFFX_Velocity", "NvngxFFX_Hudless" };

// Moves the inputs a conversion reads into the state for it, and back
static void BarrierForConvertDx12(ID3D12GraphicsCommandList* cmdList, const FfxApiResource& source,
                                  const FfxApiResource& field, bool toRead)
{
    constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    D3D12_RESOURCE_BARRIER barriers[2] {};
    UINT count = 0;

    for (const auto* input : { &source, &field })
    {
        const auto state = GetD3D12State((FfxApiResourceState) input->state);

        if (input->resource == nullptr || state == readState)
            continue;

        barriers[count++] = CD3DX12_RESOURCE_BARRIER::Transition(
            static_cast<ID3D12Resource*>(input->resource), toRead ? state : readState, toRead ? readState : state);
    }

    if (count > 0)
        cmdList->ResourceBarrier(count, barriers);
}

static FfxApiResource ConvertDx12(Nvngx_FFX_Handle* handle, ID3D12GraphicsCommandList* cmdList12,
                                  Nvngx_FFX_Input input, const FfxApiResource& source,
                                  const FfxApiResource& field, const RegionConvertParams& params,
                                  FfxApiDimensions2D size, uint32_t format)
{
    const auto targetFormat = GetConvertFormatDx12(format);
    auto& convert = handle->convertDx12[(size_t) input];

    if (convert == nullptr)
        convert = std::make_unique<RegionConvert_Dx12>(ConvertNames[(size_t) input], handle->device);

    if (!convert->IsInit() || targetFormat == DXGI_FORMAT_UNKNOWN || !source.resource ||
        field.resource == source.resource)
        return {};

    BarrierForConvertDx12(cmdList12, source, field, true);
    auto result =
        convert->Dispatch(cmdList12, static_cast<ID3D12Resource*>(source.resource),
                          static_cast<ID3D12Resource*>(field.resource), params, size.width, size.height, targetFormat);
    BarrierForConvertDx12(cmdList12, source, field, false);

    return result != nullptr ? ffxApiGetResourceDX12(result, FFX_API_RESOURCE_STATE_COMPUTE_READ) : FfxApiResource {};
}

struct InputRect
{
    int32_t x = 0;
    int32_t y = 0;
    uint32_t width = 0;
    uint32_t height = 0;

    bool SameSize(const InputRect& other) const { return width == other.width && height == other.height; }
};

// The subrect of the first prefix that has a usable one, otherwise the whole resource
static InputRect GetSubrect(NVSDK_NGX_Parameter* InParameters, std::initializer_list<std::string> prefixes,
                            const FfxApiResource& resource)
{
    for (const auto& prefix : prefixes)
    {
        uint32_t x = 0;
        uint32_t y = 0;
        uint32_t width = 0;
        uint32_t height = 0;

        InParameters->Get((prefix + "SubrectBaseX").c_str(), &x);
        InParameters->Get((prefix + "SubrectBaseY").c_str(), &y);
        InParameters->Get((prefix + "SubrectWidth").c_str(), &width);
        InParameters->Get((prefix + "SubrectHeight").c_str(), &height);

        if (width != 0 && height != 0 && (uint64_t) x + width <= resource.description.width &&
            (uint64_t) y + height <= resource.description.height)
        {
            return { (int32_t) x, (int32_t) y, width, height };
        }
    }

    return { 0, 0, resource.description.width, resource.description.height };
}

static RegionConvertParams GetRegion(const InputRect& source, const InputRect& target)
{
    RegionConvertParams params {};
    params.sourceOffset[0] = source.x;
    params.sourceOffset[1] = source.y;
    params.sourceSize[0] = (int32_t) source.width;
    params.sourceSize[1] = (int32_t) source.height;
    params.targetOffset[0] = target.x;
    params.targetOffset[1] = target.y;
    params.targetSize[0] = (int32_t) target.width;
    params.targetSize[1] = (int32_t) target.height;

    return params;
}

// Format a hudless is converted to when FFX can't take it with the backbuffer, 0 when it can't be stored
static uint32_t GetHudlessTargetFormat(int precisionGroup)
{
    switch (precisionGroup)
    {
    case 0:
        return FFX_API_SURFACE_FORMAT_R32G32B32A32_FLOAT;
    case 1:
        return FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT;
    case 2:
        return FFX_API_SURFACE_FORMAT_R8G8B8A8_UNORM;
    case 5:
        return FFX_API_SURFACE_FORMAT_R11G11B10_FLOAT;
    case 6:
        return FFX_API_SURFACE_FORMAT_R10G10B10A2_UNORM;
    default:
        return FFX_API_SURFACE_FORMAT_UNKNOWN;
    }
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_EvaluateFeature(ID3D12GraphicsCommandList* InCmdList,
                                                  const NVSDK_NGX_Handle* InFeatureHandle,
                                                  NVSDK_NGX_Parameter* InParameters,
                                                  PFN_NVSDK_NGX_ProgressCallback InCallback)
{
    // This is our handle so can cast away const
    Nvngx_FFX_Handle* InOurHandle = (Nvngx_FFX_Handle*) InFeatureHandle;

    if (!InCmdList || !InParameters || !InOurHandle)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    if (!Init())
        return NVSDK_NGX_Result_Fail;

    ClearDisableInterpolation(InCmdList, InParameters);

    auto getInput = [&](const char* name)
    {
        return GetResourceDx12(InParameters, name, FFX_API_RESOURCE_STATE_COPY_DEST);
    };

    // Logged once per change
    auto note = [&](const std::string& text)
    {
        if (!text.empty() && text != InOurHandle->lastNote)
            LOG_WARN("{}", text);

        InOurHandle->lastNote = text;
    };

    const auto backbuffer = GetResourceDx12(InParameters, "DLSSG.Backbuffer", FFX_API_RESOURCE_STATE_COMPUTE_READ);
    const auto outputFfx =
        GetResourceDx12(InParameters, "DLSSG.OutputInterpolated", FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
    const auto outputReal = GetResourceDx12(InParameters, "DLSSG.OutputReal", FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);

    const bool debugView = Config::Instance()->FGDebugView.value_or_default();

    // Both outputs always get a frame, whatever was in them would flicker
    auto finish = [&](bool generated)
    {
        // Only fake frames get the debug view, show it for the real one too to prevent flickering
        if (outputReal.resource && generated && debugView)
            CopyTexture(InCmdList, &outputReal, &outputFfx);
        else if (outputReal.resource && backbuffer.resource)
            CopyTexture(InCmdList, &outputReal, &backbuffer);

        if (!generated && outputFfx.resource && backbuffer.resource)
            CopyTexture(InCmdList, &outputFfx, &backbuffer);

        InOurHandle->historyLost = !generated;
    };

    if (!backbuffer.resource || !outputFfx.resource || backbuffer.description.width != outputFfx.description.width ||
        backbuffer.description.height != outputFfx.description.height)
    {
        note("No backbuffer or output, can't generate");
        InOurHandle->historyLost = true;
        return NVSDK_NGX_Result_FAIL_InvalidParameter;
    }

    uint32_t enableInterpolation = 1;
    InParameters->Get("DLSSG.EnableInterp", &enableInterpolation);

    if (enableInterpolation == 0)
    {
        finish(false);
        return NVSDK_NGX_Result_Success;
    }

    auto depth = getInput("DLSSG.Depth");
    auto motionVectors = getInput("DLSSG.MVecs");

    // Games stop tagging these in menus and videos. Reported as a success, a failed frame can make Streamline stop.
    if (!depth.resource || !motionVectors.resource)
    {
        note("No depth or motion vectors, repeating the frame");
        finish(false);
        return NVSDK_NGX_Result_Success;
    }

    std::string problem;

    uint32_t depthInverted = 0;
    InParameters->Get("DLSSG.DepthInverted", &depthInverted);

    uint32_t hdr = 0;
    InParameters->Get("DLSSG.ColorBuffersHDR", &hdr);

    uint32_t reset = 0;
    uint32_t orthographic = 0;
    InParameters->Get("DLSSG.OrthoProjection", &orthographic);
    void* projection = nullptr;
    CameraProjection::Frustum frustum {};
    if (orthographic || InParameters->Get("DLSSG.CameraViewToClip", &projection) != NVSDK_NGX_Result_Success ||
        !CameraProjection::GetFrustum(projection, frustum))
    {
        float n = 0.f, f = 0.f, vfov = 0.f;
        InParameters->Get("DLSSG.CameraNear", &n);
        InParameters->Get("DLSSG.CameraFar", &f);
        InParameters->Get("DLSSG.CameraFOV", &vfov);
        frustum = CameraProjection::Resolve(nullptr, true, n, f, vfov);
    }
    const bool depthPlaneInfinite = frustum.Infinite();

    ffxCreateBackendDX12Desc backendDesc {};
    backendDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;
    backendDesc.device = InOurHandle->device;

    const InputRect displayRect { 0, 0, outputFfx.description.width, outputFfx.description.height };
    const auto backbufferRect = GetSubrect(InParameters, { "DLSSG.InputBackbuffer", "DLSSG.Backbuffer" }, backbuffer);

    // FFX takes no subrects of these. The depth's size is the render resolution.
    const auto depthRect = GetSubrect(InParameters, { "DLSSG.Depth" }, depth);
    const auto velocityRect = GetSubrect(InParameters, { "DLSSG.MVecs" }, motionVectors);
    const InputRect renderRect { 0, 0, depthRect.width, depthRect.height };

    // Turns motion vectors into pixels of their own resolution
    float velocityScale[2] = { 1.0f, 1.0f };
    InParameters->Get("DLSSG.MvecScaleX", &velocityScale[0]);
    InParameters->Get("DLSSG.MvecScaleY", &velocityScale[1]);

    const float velocityToUv[2] = { velocityScale[0] / velocityRect.width, velocityScale[1] / velocityRect.height };

    constexpr const char* fieldName = "DLSSG.BidirectionalDistortionField";
    const auto field = getInput(fieldName);
    const auto fieldRect = GetSubrect(InParameters, { fieldName }, field);
    bool displayResVelocity = false;

    if (field.resource)
    {
        // The image is distorted, depth and motion vectors aren't. FFX has an input for the field, but only finds the
        // motion vectors with it and uses them undistorted. Both get distorted here instead, to fit the image like
        // without the effect. RG leads from a distorted pixel to its undistorted one, in the units of the motion
        // vectors and possibly in a low precision format. BA, the way back, isn't needed.
        uint32_t lowPrecision = 0;
        float precisionScale = 1.0f;
        float precisionBias = 0.0f;
        InParameters->Get("DLSSG.BidirectionalDistortionFieldLowPrecision.IsLowPrecision", &lowPrecision);

        if (lowPrecision != 0)
        {
            InParameters->Get("DLSSG.BidirectionalDistortionFieldLowPrecision.Scale", &precisionScale);
            InParameters->Get("DLSSG.BidirectionalDistortionFieldLowPrecision.Bias", &precisionBias);
        }

        auto depthParams = GetRegion(depthRect, renderRect);
        depthParams.mode = RegionConvertMode::Distort;
        depthParams.fieldOffset[0] = fieldRect.x;
        depthParams.fieldOffset[1] = fieldRect.y;
        depthParams.fieldSize[0] = (int32_t) fieldRect.width;
        depthParams.fieldSize[1] = (int32_t) fieldRect.height;

        auto velocityParams = GetRegion(velocityRect, renderRect);

        for (int i = 0; i < 2; i++)
        {
            depthParams.fieldScale[i] = precisionScale * velocityToUv[i];
            depthParams.fieldBias[i] = precisionBias * velocityToUv[i];
            velocityParams.fieldOffset[i] = depthParams.fieldOffset[i];
            velocityParams.fieldSize[i] = depthParams.fieldSize[i];
            velocityParams.fieldScale[i] = depthParams.fieldScale[i];
            velocityParams.fieldBias[i] = depthParams.fieldBias[i];
            velocityParams.scale[i] = velocityToUv[i];
            velocityScale[i] = 1.0f;
        }

        velocityParams.mode = RegionConvertMode::DistortVelocity;

        depth =
            ConvertDx12(InOurHandle, InCmdList, Nvngx_FFX_Input::Depth, depth,
                        field, depthParams, { renderRect.width, renderRect.height }, FFX_API_SURFACE_FORMAT_R32_FLOAT);
        motionVectors = ConvertDx12(InOurHandle, InCmdList, Nvngx_FFX_Input::Velocity, motionVectors, field, velocityParams,
                                    { renderRect.width, renderRect.height }, FFX_API_SURFACE_FORMAT_R16G16_FLOAT);
    }
    else
    {
        if (depthRect.x != 0 || depthRect.y != 0)
        {
            depth = ConvertDx12(InOurHandle, InCmdList, Nvngx_FFX_Input::Depth, depth, {}, GetRegion(depthRect, renderRect), { renderRect.width, renderRect.height },
                                FFX_API_SURFACE_FORMAT_R32_FLOAT);
        }

        // FFX takes them at render or display resolution. When those are the same both ways are too, then it doesn't
        // need a new context for a change of the render resolution.
        displayResVelocity = velocityRect.SameSize(displayRect) && !velocityRect.SameSize(renderRect);

        if (velocityRect.x != 0 || velocityRect.y != 0 || (!displayResVelocity && !velocityRect.SameSize(renderRect)))
        {
            const auto& target = displayResVelocity ? displayRect : renderRect;

            motionVectors = ConvertDx12(InOurHandle, InCmdList, Nvngx_FFX_Input::Velocity, motionVectors, {}, GetRegion(velocityRect, target),
                                        { target.width, target.height }, FFX_API_SURFACE_FORMAT_R16G16_FLOAT);

            velocityScale[0] = velocityToUv[0] * target.width;
            velocityScale[1] = velocityToUv[1] * target.height;
        }
    }

    if (!depth.resource || !motionVectors.resource)
    {
        note("Couldn't convert the depth or motion vectors");
        finish(false);
        return NVSDK_NGX_Result_Fail;
    }

    // Hudless, FFX compares it with the backbuffer pixel by pixel
    auto hudless = getInput("DLSSG.HUDLess");

    if (hudless.resource)
    {
        const auto hudlessRect = GetSubrect(InParameters, { "DLSSG.HUDLess" }, hudless);
        const auto backbufferGroup = FormatPrecisionGroup(backbuffer.description.format);
        const auto hudlessGroup = FormatPrecisionGroup(hudless.description.format);

        const bool wholeSize =
            hudless.description.width == displayRect.width && hudless.description.height == displayRect.height;
        const bool sameArea = hudlessRect.SameSize(backbufferRect);
        const bool aligned =
            wholeSize && (!sameArea || (hudlessRect.x == backbufferRect.x && hudlessRect.y == backbufferRect.y));

        if (!aligned || backbufferGroup == -1 || hudlessGroup != backbufferGroup)
        {
            const auto targetFormat = GetHudlessTargetFormat(backbufferGroup);

            if ((aligned || sameArea) && targetFormat != FFX_API_SURFACE_FORMAT_UNKNOWN)
            {
                auto params = aligned ? GetRegion(displayRect, displayRect) : GetRegion(hudlessRect, backbufferRect);
                params.encodeSrgb = hudless.description.format == FFX_API_SURFACE_FORMAT_R8G8B8A8_SRGB ||
                                    hudless.description.format == FFX_API_SURFACE_FORMAT_B8G8R8A8_SRGB;

                hudless =
                    ConvertDx12(InOurHandle, InCmdList, Nvngx_FFX_Input::Hudless, hudless, {}, params, { displayRect.width, displayRect.height }, targetFormat);
            }
            else
            {
                problem = std::format("Ignoring a hudless of {}x{}, format {}, it doesn't fit the {}x{} backbuffer of "
                                      "format {}",
                                      hudlessRect.width, hudlessRect.height, hudless.description.format,
                                      backbufferRect.width, backbufferRect.height, backbuffer.description.format);
                hudless = {};
            }
        }
    }

    note(problem);

    const auto backbufferFormatFfx = backbuffer.description.format;
    uint32_t hudlessFormatFfx = hudless.resource ? hudless.description.format : 0;
    // A temporarily missing HUD should not force a new context if the old override is still compatible.
    if (!hudless.resource && FormatPrecisionGroup(InOurHandle->hudlessFormat) == FormatPrecisionGroup(backbufferFormatFfx))
        hudlessFormatFfx = InOurHandle->hudlessFormat;

    uint32_t mvsJittered = 0;
    InParameters->Get("DLSSG.MvecJittered", &mvsJittered);
    const bool resized = outputFfx.description.width != InOurHandle->swapchainWidth ||
                         outputFfx.description.height != InOurHandle->swapchainHeight;
    const auto maxWidth = std::max({ displayRect.width, renderRect.width, resized ? 0u : InOurHandle->maxRenderWidth });
    const auto maxHeight = std::max({ displayRect.height, renderRect.height, resized ? 0u : InOurHandle->maxRenderHeight });
    const bool outputMismatch = resized || InOurHandle->backbufferFormat != backbufferFormatFfx ||
                                InOurHandle->hudlessFormat != hudlessFormatFfx ||
                                InOurHandle->displayVelocity != displayResVelocity ||
                                InOurHandle->highDynamicRange != (hdr != 0) || InOurHandle->jittered != (mvsJittered != 0) ||
                                InOurHandle->maxRenderWidth != maxWidth || InOurHandle->maxRenderHeight != maxHeight;

    InOurHandle->backbufferFormat = backbufferFormatFfx;
    InOurHandle->hudlessFormat = hudlessFormatFfx;
    InOurHandle->displayVelocity = displayResVelocity;
    InOurHandle->highDynamicRange = hdr != 0;
    InOurHandle->jittered = mvsJittered != 0;
    InOurHandle->maxRenderWidth = maxWidth;
    InOurHandle->maxRenderHeight = maxHeight;

    // Depth mode and version are creation flags. A change of FOV or of the
    // finite distances alone must not rebuild the context.
    const int fgIndex = Config::Instance()->FfxFGIndex.value_or_default();
    const bool setupChanged = InOurHandle->infiniteDepth != depthPlaneInfinite ||
                              InOurHandle->invertedDepth != (depthInverted != 0) || InOurHandle->fgIndex != fgIndex;
    if (State::Instance().fgChanged || outputMismatch || setupChanged)
    {
        InOurHandle->createFailed = false;
        InOurHandle->swapchainWidth = outputFfx.description.width;
        InOurHandle->swapchainHeight = outputFfx.description.height;
        InOurHandle->infiniteDepth = depthPlaneInfinite;
        InOurHandle->invertedDepth = depthInverted != 0;
        InOurHandle->fgIndex = fgIndex;
        if (InOurHandle->fgContext && InOurHandle->fgContext->ctx)
            Util::DelayedDestroy(std::move(InOurHandle->fgContext));
    }
    else if (InOurHandle->createFailed)
        return NVSDK_NGX_Result_Fail;

    State::Instance().fgChanged = false;

    if (!InOurHandle->fgContext)
        InOurHandle->fgContext = std::make_unique<ffxContext_wrap>();

    if (InOurHandle->fgContext->ctx == nullptr)
    {
        InOurHandle->historyLost = true;
        ffxQueryDescGetVersions versionQuery {};
        versionQuery.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
        versionQuery.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;
        versionQuery.device = InOurHandle->device;
        uint64_t versionCount = 0;
        versionQuery.outputCount = &versionCount;
        // get number of versions for allocation
        FfxApiProxy::D3D12_Query(nullptr, &versionQuery.header);

        State::Instance().ffxFGVersionIds.resize(versionCount);
        State::Instance().ffxFGVersionNames.resize(versionCount);
        versionQuery.versionIds = State::Instance().ffxFGVersionIds.data();
        versionQuery.versionNames = State::Instance().ffxFGVersionNames.data();
        // fill version ids and names arrays.
        FfxApiProxy::D3D12_Query(nullptr, &versionQuery.header);

        ffxCreateContextDescFrameGeneration createFg {};
        createFg.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;

        createFg.displaySize = { outputFfx.description.width, outputFfx.description.height };
        createFg.maxRenderSize = { maxWidth, maxHeight };

        createFg.flags = 0;

        if (hdr)
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_HIGH_DYNAMIC_RANGE;

        if (depthInverted)
        {
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DEPTH_INVERTED;
        }

        if (mvsJittered)
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_MOTION_VECTORS_JITTER_CANCELLATION;

        if (displayResVelocity)
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS;

        if (Config::Instance()->FGAsync.value_or_default())
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_ASYNC_WORKLOAD_SUPPORT;

        if (depthPlaneInfinite)
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DEPTH_INFINITE;

        if (spdlog::default_logger()->level() == SPDLOG_LEVEL_TRACE)
            createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DEBUG_CHECKING;

        createFg.backBufferFormat = backbufferFormatFfx;
        createFg.header.pNext = &backendDesc.header;

        ffxCreateContextDescFrameGenerationHudless hudlessFormat {};

        if (hudlessFormatFfx != 0 && backbufferFormatFfx != hudlessFormatFfx)
        {
            hudlessFormat.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION_HUDLESS;
            hudlessFormat.hudlessBackBufferFormat = hudlessFormatFfx;

            hudlessFormat.header.pNext = createFg.header.pNext;
            createFg.header.pNext = &hudlessFormat.header;
        }

        {
            if (!versionCount || versionCount > State::Instance().ffxFGVersionIds.size() ||
                versionCount > State::Instance().ffxFGVersionNames.size())
            {
                InOurHandle->createFailed = true;
                return NVSDK_NGX_Result_Fail;
            }
            if (fgIndex < 0 || static_cast<uint64_t>(fgIndex) >= versionCount)
            {
                Config::Instance()->FfxFGIndex.set_volatile_value(0);
                InOurHandle->fgIndex = 0;
            }

            ffxOverrideVersion override = { 0 };
            override.header.type = FFX_API_DESC_TYPE_OVERRIDE_VERSION;
            override.versionId = State::Instance().ffxFGVersionIds[InOurHandle->fgIndex];

            backendDesc.header.pNext = &override.header;

            _version.parse_version(
                State::Instance().ffxFGVersionNames[InOurHandle->fgIndex]);

            ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
            ScopedSkipHeapCapture skipHeapCapture {};
            ffxReturnCode_t retCode =
                FfxApiProxy::D3D12_CreateContext(&InOurHandle->fgContext->ctx, &createFg.header, nullptr);

            backendDesc.header.pNext = nullptr;
            if (retCode != FFX_API_RETURN_OK)
            {
                finish(false);
                LOG_ERROR("Failed to create FFX context: {:X}", retCode);

                // Only retry on change, failed create context seems to leak memory
                InOurHandle->createFailed = true;

                return NVSDK_NGX_Result_Fail;
            }
        }
    }

    InParameters->Get("DLSSG.Reset", &reset);

    InOurHandle->lastFrameId++; // TODO: somehow grab the proper one

    ffxConfigureDescFrameGeneration configureDesc {};
    configureDesc.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION;
    configureDesc.frameGenerationEnabled = true;
    configureDesc.allowAsyncWorkloads = Config::Instance()->FGAsync.value_or_default();
    configureDesc.flags = FFX_FRAMEGENERATION_FLAG_NO_SWAPCHAIN_CONTEXT_NOTIFY;

    if (Config::Instance()->FGDebugView.value_or_default())
        configureDesc.flags |= FFX_FRAMEGENERATION_FLAG_DRAW_DEBUG_VIEW;

    configureDesc.frameID = InOurHandle->lastFrameId;

    configureDesc.generationRect = { backbufferRect.x, backbufferRect.y, (int32_t) backbufferRect.width,
                                     (int32_t) backbufferRect.height };
    configureDesc.HUDLessColor = hudless;

    auto retCode = FfxApiProxy::D3D12_Configure(&InOurHandle->fgContext->ctx, &configureDesc.header);

    if (retCode != FFX_API_RETURN_OK)
    {
        finish(false);
        LOG_ERROR("Failed to configure FFX");
        return NVSDK_NGX_Result_Fail;
    }

    ffxConfigureDescGlobalDebug1 fgLogging = {};
    fgLogging.header.type = FFX_API_CONFIGURE_DESC_TYPE_GLOBALDEBUG1;
    fgLogging.fpMessage = &fgLogCallback;
    fgLogging.debugLevel = FFX_API_CONFIGURE_GLOBALDEBUG_LEVEL_VERBOSE;
    ffxReturnCode_t loggingRetCode = FfxApiProxy::D3D12_Configure(&InOurHandle->fgContext->ctx, &fgLogging.header);

    ffxDispatchDescFrameGenerationPrepareCameraInfo dfgCameraData {};
    dfgCameraData.header.type = FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION_PREPARE_CAMERAINFO;
    dfgCameraData.header.pNext = &backendDesc.header;

    InParameters->Get("DLSSG.CameraPosX", &dfgCameraData.cameraPosition[0]);
    InParameters->Get("DLSSG.CameraPosY", &dfgCameraData.cameraPosition[1]);
    InParameters->Get("DLSSG.CameraPosZ", &dfgCameraData.cameraPosition[2]);
    InParameters->Get("DLSSG.CameraUpX", &dfgCameraData.cameraUp[0]);
    InParameters->Get("DLSSG.CameraUpY", &dfgCameraData.cameraUp[1]);
    InParameters->Get("DLSSG.CameraUpZ", &dfgCameraData.cameraUp[2]);
    InParameters->Get("DLSSG.CameraRightX", &dfgCameraData.cameraRight[0]);
    InParameters->Get("DLSSG.CameraRightY", &dfgCameraData.cameraRight[1]);
    InParameters->Get("DLSSG.CameraRightZ", &dfgCameraData.cameraRight[2]);
    InParameters->Get("DLSSG.CameraFwdX", &dfgCameraData.cameraForward[0]);
    InParameters->Get("DLSSG.CameraFwdY", &dfgCameraData.cameraForward[1]);

    const bool cameraSuccess =
        InParameters->Get("DLSSG.CameraFwdZ", &dfgCameraData.cameraForward[2]) == NVSDK_NGX_Result_Success;

    ffxDispatchDescFrameGenerationPrepare dispatchPrepareDesc {};
    dispatchPrepareDesc.header.type = FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION_PREPARE;

    if (cameraSuccess)
        dispatchPrepareDesc.header.pNext = &dfgCameraData.header;
    else
        dispatchPrepareDesc.header.pNext = &backendDesc.header;

    dispatchPrepareDesc.commandList = InCmdList;
    dispatchPrepareDesc.frameID = InOurHandle->lastFrameId;
    dispatchPrepareDesc.flags = 0;

    dispatchPrepareDesc.renderSize = { renderRect.width, renderRect.height };

    InParameters->Get("DLSSG.JitterOffsetX", &dispatchPrepareDesc.jitterOffset.x);
    InParameters->Get("DLSSG.JitterOffsetY", &dispatchPrepareDesc.jitterOffset.y);

    dispatchPrepareDesc.motionVectorScale = { velocityScale[0], velocityScale[1] };

    dispatchPrepareDesc.viewSpaceToMetersFactor = 1.0f; // TODO: try query
    dispatchPrepareDesc.frameTimeDelta = 1000.0f / 60.0f;

    dispatchPrepareDesc.cameraNear = frustum.nearPlane;
    dispatchPrepareDesc.cameraFar = frustum.DispatchFar(false);
    dispatchPrepareDesc.cameraFovAngleVertical = frustum.verticalFov;

    dispatchPrepareDesc.motionVectors = motionVectors;
    dispatchPrepareDesc.depth = depth;

    retCode = FfxApiProxy::D3D12_Dispatch(&InOurHandle->fgContext->ctx, &dispatchPrepareDesc.header);

    if (retCode != FFX_API_RETURN_OK)
    {
        finish(false);
        LOG_ERROR("Failed to dispatch[1] FFX");
        return NVSDK_NGX_Result_Fail;
    }

    ffxDispatchDescFrameGeneration dispatchDesc {};
    dispatchDesc.header.type = FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION;
    // dispatchDesc.header.pNext = &dispatchPrepareDesc.header;

    dispatchDesc.commandList = InCmdList;
    dispatchDesc.frameID = InOurHandle->lastFrameId;

    dispatchDesc.backbufferTransferFunction =
        hdr ? FFX_API_BACKBUFFER_TRANSFER_FUNCTION_PQ : FFX_API_BACKBUFFER_TRANSFER_FUNCTION_SRGB;

    if (hdr && QueryHDRLuminanceRange(InParameters, InOurHandle))
    {

        dispatchDesc.minMaxLuminance[0] = InOurHandle->hdrMinLuminance;
        dispatchDesc.minMaxLuminance[1] = InOurHandle->hdrMaxLuminance;
    }
    else
    {
        dispatchDesc.minMaxLuminance[0] = 0.0001f;
        dispatchDesc.minMaxLuminance[1] = 1000.0f;
    }

    dispatchDesc.numGeneratedFrames = 1;
    dispatchDesc.outputs[0] = outputFfx;
    dispatchDesc.presentColor = backbuffer;
    dispatchDesc.reset = reset || InOurHandle->historyLost;
    dispatchDesc.generationRect = configureDesc.generationRect;

    retCode = FfxApiProxy::D3D12_Dispatch(&InOurHandle->fgContext->ctx, &dispatchDesc.header);
    finish(retCode == FFX_API_RETURN_OK);
    if (retCode != FFX_API_RETURN_OK)
    {
        LOG_ERROR("Failed to dispatch[2] FFX");
        return NVSDK_NGX_Result_Fail;
    }

    return NVSDK_NGX_Result_Success;
}

static NVSDK_NGX_Result GetCurrentSettingsCallback(Nvngx_FFX_Handle* InHandle, NVSDK_NGX_Parameter* InParameters)
{
    if (!InHandle || !InParameters)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    InParameters->Set("DLSSG.MustCallEval", 1);
    InParameters->Set("DLSSG.BurstCaptureRunning", 0);

    return NVSDK_NGX_Result_Success;
}

static NVSDK_NGX_Result EstimateVRAMCallback(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
                                             uint32_t, uint32_t, size_t* EstimatedSize)
{
    // Assume 300MB
    if (EstimatedSize)
        *EstimatedSize = 300 * 1024 * 1024;

    return NVSDK_NGX_Result_Success;
}

NVSDK_NGX_Result Nvngx_FFX::D3D12_PopulateParameters_Impl(NVSDK_NGX_Parameter* InParameters)
{
    if (!InParameters)
        return NVSDK_NGX_Result_FAIL_InvalidParameter;

    InParameters->Set("DLSSG.GetCurrentSettingsCallback", &GetCurrentSettingsCallback);
    InParameters->Set("DLSSG.EstimateVRAMCallback", &EstimateVRAMCallback);

    // if (inited) // Query FFX
    InParameters->Set("DLSSG.MultiFrameCountMax", 1);

    return NVSDK_NGX_Result_Success;
}
