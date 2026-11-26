#include "pch.h"

#include "FSRFG_Dx12.h"
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <framegen/lifecycle/ProviderInput103.h>
#include <dlssnr/amd/GraphicsTracker.h>
#include <dlssnr/amd/GraphicsRestoreDx12.h>
#include <hooks/D3D12_Hooks.h>

#include <State.h>
#include <Util.h>

#include <hudfix/Hudfix_Dx11.h>
#include <hudfix/Hudfix_Dx12.h>

#include <menu/menu_overlay_dx.h>
#include <misc/DeferredRelease.h>
#include <misc/GpuCopyRetirement103.h>

#include <magic_enum.hpp>
#include <DirectXMath.h>

using namespace DirectX;

#define FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_MAJOR 3
#define FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_MINOR 1
#define FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_PATCH 6

#define FFX_FRAMEGENERATION_SWAPCHAIN_DX12_MAKE_VERSION(major, minor, patch)                                           \
    (((major) << 22) | ((minor) << 12) | (patch))

#define FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION                                                                     \
    FFX_FRAMEGENERATION_SWAPCHAIN_DX12_MAKE_VERSION(FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_MAJOR,                  \
                                                    FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_MINOR,                  \
                                                    FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION_PATCH)

#define FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_VERSION_DX12 0x3000bu
struct ffxCreateContextDescFrameGenerationSwapChainVersionDX12
{
    ffxCreateContextDescHeader header; ///< Description header for frame generation swapchain version context creation.
    uint32_t version;                  ///< The API version the application was built against. This must be set to
                                       ///< FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION.
};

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

inline static int GetFormatGroup(DXGI_FORMAT format)
{
    switch (format)
    {

    case DXGI_FORMAT_R32G32B32A32_TYPELESS:
    case DXGI_FORMAT_R32G32B32A32_FLOAT:
    case DXGI_FORMAT_R32G32B32A32_UINT:
    case DXGI_FORMAT_R32G32B32A32_SINT:
        return 1;

    case DXGI_FORMAT_R32G32B32_TYPELESS:
    case DXGI_FORMAT_R32G32B32_FLOAT:
    case DXGI_FORMAT_R32G32B32_UINT:
    case DXGI_FORMAT_R32G32B32_SINT:
        return 2;

    case DXGI_FORMAT_R16G16B16A16_TYPELESS:
    case DXGI_FORMAT_R16G16B16A16_FLOAT:
    case DXGI_FORMAT_R16G16B16A16_UNORM:
    case DXGI_FORMAT_R16G16B16A16_UINT:
    case DXGI_FORMAT_R16G16B16A16_SNORM:
    case DXGI_FORMAT_R16G16B16A16_SINT:
        return 3;

    case DXGI_FORMAT_R10G10B10A2_TYPELESS:
    case DXGI_FORMAT_R10G10B10A2_UNORM:
    case DXGI_FORMAT_R10G10B10A2_UINT:
        return 4;

    case DXGI_FORMAT_R11G11B10_FLOAT:
        return 5;

    case DXGI_FORMAT_R8G8B8A8_TYPELESS:
    case DXGI_FORMAT_R8G8B8A8_UNORM:
    case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
    case DXGI_FORMAT_R8G8B8A8_UINT:
    case DXGI_FORMAT_R8G8B8A8_SNORM:
    case DXGI_FORMAT_R8G8B8A8_SINT:
        return 6;

    case DXGI_FORMAT_B5G6R5_UNORM:
        return 7;

    case DXGI_FORMAT_B5G5R5A1_UNORM:
        return 8;

    case DXGI_FORMAT_B8G8R8A8_UNORM:
    case DXGI_FORMAT_B8G8R8A8_TYPELESS:
    case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
        return 9;

    case DXGI_FORMAT_R10G10B10_XR_BIAS_A2_UNORM:
        return 10;

    case DXGI_FORMAT_B8G8R8X8_UNORM:
    case DXGI_FORMAT_B8G8R8X8_TYPELESS:
    case DXGI_FORMAT_B8G8R8X8_UNORM_SRGB:
        return 11;

    default:
        return -1;
    }
}

inline static bool CompareResourceFormats(DXGI_FORMAT sc, DXGI_FORMAT hudless)
{
    if (sc == hudless)
        return true;

    auto scGroup = GetFormatGroup(sc);
    auto hudlessGroup = GetFormatGroup(hudless);
    return scGroup == hudlessGroup;
}

static inline void ResourceBarrier(ID3D12GraphicsCommandList* InCommandList, ID3D12Resource* InResource,
                                   D3D12_RESOURCE_STATES InBeforeState, D3D12_RESOURCE_STATES InAfterState)
{
    if (InBeforeState == InAfterState)
        return;

    D3D12_RESOURCE_BARRIER barrier = {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition.pResource = InResource;
    barrier.Transition.StateBefore = InBeforeState;
    barrier.Transition.StateAfter = InAfterState;
    barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    InCommandList->ResourceBarrier(1, &barrier);
}

namespace
{
class ScopedFsrConversion103
{
    ID3D12GraphicsCommandList* _list = nullptr;
    bool _ready = false, _recorded = false;
    bool _previousTracking = false, _previousArmed = false;
    AmdPreSr::GraphicsSnap::GraphicsSnapshot _snapshot {};
    AmdPreSr::GraphicsSnap::RestorePlan _restore {};
    std::optional<ScopedSkipHeapCapture> _skipHeap;
    std::optional<AmdPreSr::GraphicsSnap::ScopedCaptureSuppression> _suppression;

  public:
    explicit ScopedFsrConversion103(ID3D12GraphicsCommandList* list) : _list(list)
    {
        using namespace AmdPreSr::GraphicsSnap;
        if (!list || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT ||
            !GraphicsTracker().TryFreeze(reinterpret_cast<std::uint64_t>(list), _snapshot))
            return;
        Microsoft::WRL::ComPtr<ID3D12Device> device;
        if (FAILED(list->GetDevice(IID_PPV_ARGS(&device))) || !device ||
            FAILED(device->GetDeviceRemovedReason()) || !PinOmForRestore(device.Get(), _snapshot) ||
            !BuildRestorePlan(_snapshot, _restore))
            return;
        _previousTracking = D3D12Hooks::IsRootSignatureTrackingEnabled();
        _previousArmed = RestoreArmed();
        _skipHeap.emplace();
        _suppression.emplace(reinterpret_cast<std::uint64_t>(list));
        D3D12Hooks::SetRootSignatureTracking(false);
        g_restoreArmed = true;
        _ready = true;
    }
    ~ScopedFsrConversion103()
    {
        if (!_ready)
            return;
        if (_recorded)
            AmdPreSr::GraphicsSnap::ApplyRestorePlan(_list, _snapshot, _restore);
        AmdPreSr::GraphicsSnap::g_restoreArmed = _previousArmed;
        D3D12Hooks::SetRootSignatureTracking(_previousTracking);
    }
    bool Ready() const { return _ready; }
    void Recorded() { _recorded = true; }
};
}

bool FSRFG_Dx12::HudlessFormatTransfer(int index, ID3D12Device* device, DXGI_FORMAT targetFormat,
                                       Dx12Resource* resource)
{
    if (!resource || !resource->GetResource() || index < 0 || index >= BUFFER_COUNT) return false;
    if (!_hudlessTransfer[index] || !_hudlessTransfer[index]->IsFormatCompatible(targetFormat))
    {
        _hudlessTransfer[index] = std::make_unique<FT_Dx12>("FormatTransfer", device, targetFormat);
        return false;
    }
    auto* transfer = _hudlessTransfer[index].get();
    if (!transfer->CreateBufferResource(device, resource->GetResource(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS))
        return false;
    auto* list = resource->cmdList ? resource->cmdList : GetUICommandList(index);
    if (!list) return false;
    // A caller's source may be valid only in this recording. Conversion stays
    // in that same list and restores its complete observed graphics state.
    std::optional<ScopedFsrConversion103> restore;
    if (resource->cmdList)
    {
        restore.emplace(list);
        if (!restore->Ready()) return false;
    }
    const auto identity = reinterpret_cast<std::uintptr_t>(list);
    const auto generation = FrameLifecycle::Dx12::Uses().Generation(identity);
    if (!FrameLifecycle::Dx12::Uses().KeepBatch(identity, generation,
            { resource->GetResource(), transfer->Buffer() }, {}, { transfer->Buffer() }))
        return false;
    if (!transfer->SetBufferState(list, D3D12_RESOURCE_STATE_UNORDERED_ACCESS)) return false;
    ResourceBarrier(list, resource->GetResource(), resource->state, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    const bool transferred = transfer->Dispatch(list, resource->GetResource(), transfer->Buffer());
    if (transferred && restore) restore->Recorded();
    ResourceBarrier(list, resource->GetResource(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, resource->state);
    if (!transferred) return false;
    resource->copy = transfer->Buffer();
    resource->state = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    resource->cmdList = list;
    resource->RecordCopyReceipt(list, generation);
    return true;
}

bool FSRFG_Dx12::UIFormatTransfer(int index, ID3D12Device* device, ID3D12GraphicsCommandList* cmdList,
                                  DXGI_FORMAT targetFormat, Dx12Resource* resource)
{
    if (_uiTransfer[index].get() == nullptr || !_uiTransfer[index].get()->IsFormatCompatible(targetFormat))
    {
        LOG_DEBUG("Format change, recreate the FormatTransfer");

        if (_uiTransfer[index].get() != nullptr)
            _uiTransfer[index].reset();

        _uiTransfer[index] = std::make_unique<FT_Dx12>("FormatTransfer", device, targetFormat);

        return false;
    }

    if (_uiTransfer[index].get() != nullptr &&
        _uiTransfer[index].get()->CreateBufferResource(device, resource->GetResource(),
                                                       D3D12_RESOURCE_STATE_UNORDERED_ACCESS))
    {
        ResourceBarrier(cmdList, resource->GetResource(), resource->state,
                        D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);

        const bool transferred =
            _uiTransfer[index].get()->Dispatch(cmdList, resource->GetResource(), _uiTransfer[index].get()->Buffer());

        ResourceBarrier(cmdList, resource->GetResource(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                        resource->state);

        if (!transferred)
            return false;

        resource->copy = _uiTransfer[index].get()->Buffer();
        return true;
    }

    return false;
}

typedef struct FfxSwapchainFramePacingTuning
{
    float safetyMarginInMs;  // in Millisecond. Default is 0.1ms
    float varianceFactor;    // valid range [0.0,1.0]. Default is 0.1
    bool allowHybridSpin;    // Allows pacing spinlock to sleep. Default is false.
    uint32_t hybridSpinTime; // How long to spin if allowHybridSpin is true. Measured in timer resolution units. Not
                             // recommended to go below 2. Will result in frequent overshoots. Default is 2.
    bool allowWaitForSingleObjectOnFence; // Allows WaitForSingleObject instead of spinning for fence value. Default is
                                          // false.
} FfxSwapchainFramePacingTuning;

void FSRFG_Dx12::ConfigureFramePaceTuning()
{
    if (_swapChainContext == nullptr)
        return;

    const bool supported = Version() >= feature_version { 3, 1, 3 };
    _framePaceTuning.Configure(*Config::Instance(), supported, [this](const FsrFramePacingTuning::Settings& settings)
    {
        FfxSwapchainFramePacingTuning fpt { 0.1f, 0.1f, false, 2, false };
        if (settings.enabled)
        {
            fpt = { settings.safetyMarginInMs, settings.varianceFactor, settings.allowHybridSpin,
                    settings.hybridSpinTime, settings.allowWaitForSingleObjectOnFence };
        }

        ffxConfigureDescFrameGenerationSwapChainKeyValueDX12 cfgDesc {};
        cfgDesc.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_KEYVALUE_DX12;
        cfgDesc.key = 2; // FfxSwapchainFramePacingTuning
        cfgDesc.ptr = &fpt;

        auto context = _swapChainContext;
        const auto result = FfxApiProxy::D3D12_Configure(&context, &cfgDesc.header);
        LOG_DEBUG("Frame pacing tuning configure result: {}", FfxApiProxy::ReturnCodeToString(result));
        return result == FFX_API_RETURN_OK;
    });
}

feature_version FSRFG_Dx12::Version()
{

    if (_fgContext == nullptr && _version.major == 0)
    {
        if (!FfxApiProxy::IsFGReady())
            FfxApiProxy::InitFfxDx12();

        if (FfxApiProxy::IsFGReady())
            _version = FfxApiProxy::VersionDx12_FG();
    }

    return _version;
}

HWND FSRFG_Dx12::Hwnd() { return _hwnd; }

const char* FSRFG_Dx12::Name() { return "FSR-FG"; }

static void fgLogCallback(uint32_t type, const wchar_t* message)
{
    auto message_str = wstring_to_string(std::wstring(message));

    if (type == FFX_API_MESSAGE_TYPE_ERROR)
        spdlog::error("FFX FG Callback: {}", message_str);
    else if (type == FFX_API_MESSAGE_TYPE_WARNING)
        spdlog::warn("FFX FG Callback: {}", message_str);
}

ffxReturnCode_t FSRFG_Dx12::ConfigureInputs103(std::shared_ptr<InputFrame103> inputs,
                                             ffxConfigureDescFrameGeneration& fgConfig)
{
    using namespace FrameLifecycle::Dx12;
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    const auto refuse = [&] {
        if (inputs) _inputUses103.CancelUnexposed(inputs->use);
        return FFX_API_RETURN_ERROR;
    };
    if (!operation || !inputs || !_fgContext || !_applicationCommandQueue103 ||
        inputs->key != FSRInputUses103::Key{ reinterpret_cast<std::uintptr_t>(_fgContext), Identity(_swapChain),
                                            _inputEpoch103, fgConfig.frameID } ||
        !inputs->depth.GetResource() || !inputs->motion.GetResource())
        return refuse();
    std::vector<IUnknown*> resources;
    for (auto* resource : { &inputs->depth, &inputs->motion, &inputs->hudless, &inputs->distortion })
    {
        if (!resource->GetResource()) continue;
        if ((resource == &inputs->hudless || resource == &inputs->distortion) &&
            (resource->copy || resource->copyProducer103) &&
            !ProducerReadyForQueue103(resource->copyProducer103, _applicationCommandQueue103))
            return refuse();
        resources.push_back(resource->GetResource());
    }
    if (!inputs->use)
        inputs->use = _inputUses103.Reserve(inputs->key, std::move(resources), _applicationCommandQueue103);
    if (!inputs->use || !_inputUses103.Expose(inputs->use)) return refuse();
    // A failed SDK call can partially change its CPU configuration. No old
    // callback is admitted against that uncertain configuration.
    _configuredInputs103.reset();
    const auto result = FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header);
    if (result == FFX_API_RETURN_OK)
    {
        _inputUses103.Configured(inputs->use);
        _configuredInputs103 = inputs;
        for (auto* resource : { &inputs->depth, &inputs->motion, &inputs->hudless, &inputs->distortion })
            if (resource->copy) GpuCopyRetirement103::ObserveUses(resource->GetResource());
    }
    return result;
}

bool FSRFG_Dx12::BindInputCallback103(ffxDispatchDescFrameGeneration* params,
                                     std::shared_ptr<InputFrame103>& inputs)
{
    using namespace FrameLifecycle::Dx12;
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation || !params || !params->commandList || !_configuredInputs103 ||
        _configuredInputs103->key != FSRInputUses103::Key{
            reinterpret_cast<std::uintptr_t>(_fgContext), Identity(_swapChain), _inputEpoch103, params->frameID })
        return false;
    const auto candidate = _configuredInputs103;
    for (auto* resource : { &candidate->hudless, &candidate->distortion })
        if (resource->GetResource() && (resource->copy || resource->copyProducer103) &&
            !ProducerReadyForQueue103(resource->copyProducer103, _applicationCommandQueue103))
            return false;
    if (!_inputUses103.Bind(candidate->use, reinterpret_cast<std::uintptr_t>(params->commandList))) return false;
    inputs = candidate;
    return true;
}

bool FSRFG_Dx12::OrderPrepareForPresent103(int index)
{
    using namespace FrameLifecycle::Dx12;
    if (index < 0 || index >= BUFFER_COUNT || !_applicationCommandQueue103) return false;
    const auto point = Uses().SingleExecutionPoint(_fgSubmittedUse103[index]);
    if (!point) return false;
    if (point->Complete()) return true;
    if (GpuFence::Read(point->Fence(), point->value) != GpuFence::State::Pending) return false;
    const auto queue = Identity(point->Queue());
    if (!queue) return false;
    if (queue == Identity(_applicationCommandQueue103)) return true;
    // Public swapchain contract: its interpolation queue waits for work on the
    // initialization application queue. Join an actual foreign Prepare point
    // there before Present; no CPU wait and no inference from the mutable field.
    return SUCCEEDED(_applicationCommandQueue103->Wait(point->Fence(), point->value));
}

bool FSRFG_Dx12::OrderInputsForPrepare103(const std::shared_ptr<InputFrame103>& inputs, int index)
{
    using namespace FrameLifecycle::Dx12;
    if (!inputs || index < 0 || index >= BUFFER_COUNT || !_fgRecordingQueue103[index]) return false;
    auto* queue = _fgRecordingQueue103[index];
    const auto consumer = Identity(queue);
    if (!consumer) return false;
    for (auto* resource : { &inputs->depth, &inputs->motion })
    {
        if (!resource->GetResource()) return false;
        if (!resource->copy && !resource->copyProducer103) continue;
        const auto point = Uses().SingleExecutionPoint(resource->copyProducer103);
        if (!point) return false;
        if (point->Complete()) continue;
        if (GpuFence::Read(point->Fence(), point->value) != GpuFence::State::Pending) return false;
        const auto producer = Identity(point->Queue());
        if (!producer) return false;
        if (producer != consumer && FAILED(queue->Wait(point->Fence(), point->value))) return false;
    }
    return true;
}

bool FSRFG_Dx12::Dispatch()
{
    LOG_FUNC();

    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation) return false;
    std::unique_lock callbackLock(_callbackResourceMutex, std::try_to_lock);
    if (!callbackLock) return false;

    if (_fgContext == nullptr)
    {
        LOG_DEBUG("No fg context");
        return false;
    }

    UINT64 willDispatchFrame = 0;
    auto fIndex = GetDispatchIndex(willDispatchFrame);
    if (fIndex < 0)
        return false;

    if (!IsActive() || IsPaused())
        return false;

    auto& state = State::Instance();
    auto config = Config::Instance();

    if (_framePaceTuning.NeedsUpdate())
        ConfigureFramePaceTuning();

    _reprojectionActive = config->FGReprojectionEnabled.value_or_default() && HasReprojection();

    LOG_DEBUG("_frameCount: {}, willDispatchFrame: {}, fIndex: {}", _frameCount, willDispatchFrame, fIndex);

    auto inputs = std::make_shared<InputFrame103>();
    inputs->key = { reinterpret_cast<std::uintptr_t>(_fgContext), FrameLifecycle::Dx12::Identity(_swapChain),
                    _inputEpoch103, willDispatchFrame };
    {
        std::shared_lock resourceLock(_resourceMutex[fIndex]);
        const auto select = [&](FG_ResourceType type, Dx12Resource& output) {
            const auto ready = _resourceReady[fIndex].find(type);
            const auto resource = _frameResources[fIndex].find(type);
            if (ready != _resourceReady[fIndex].end() && ready->second && resource != _frameResources[fIndex].end())
                output = resource->second;
        };
        select(FG_ResourceType::Depth, inputs->depth);
        select(FG_ResourceType::Velocity, inputs->motion);
        select(FG_ResourceType::HudlessColor, inputs->hudless);
        select(FG_ResourceType::Distortion, inputs->distortion);
        inputs->reset = _reset[fIndex] != 0;
        if (!inputs->depth.GetResource() || !inputs->motion.GetResource()) return false;
        // Acquire strong refs while the real resource-map lock still protects
        // the snapshot. Later ring updates cannot replace callback inputs.
        std::vector<IUnknown*> resources;
        for (auto* resource : { &inputs->depth, &inputs->motion, &inputs->hudless, &inputs->distortion })
            if (resource->GetResource()) resources.push_back(resource->GetResource());
        inputs->use = _inputUses103.Reserve(inputs->key, std::move(resources), _applicationCommandQueue103);
        if (!inputs->use) return false;
    }

    ffxConfigureDescFrameGeneration fgConfig = {};
    fgConfig.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION;

    ffxConfigureDescFrameGenerationRegisterDistortionFieldResource distortionFieldDesc {};
    distortionFieldDesc.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION_REGISTERDISTORTIONRESOURCE;

    {
        auto* distortion = &inputs->distortion;
        if (distortion->GetResource())
        {
            LOG_TRACE("Using Distortion Field: {:X}", (size_t) distortion->GetResource());

            distortionFieldDesc.distortionField =
                ffxApiGetResourceDX12(distortion->GetResource(), GetFfxApiState(distortion->state));

            distortionFieldDesc.header.pNext = fgConfig.header.pNext;
            fgConfig.header.pNext = &distortionFieldDesc.header;
        }
    }

    ffxConfigureDescFrameGenerationSwapChainRegisterUiResourceDX12 uiDesc {};
    uiDesc.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_REGISTERUIRESOURCE_DX12;
    uiDesc.uiResource = FfxApiResource({});

    {
        auto* hudless = &inputs->hudless;

        if (hudless->GetResource())
        {
            LOG_TRACE("Using hudless: {:X}", (size_t) hudless->GetResource());

            fgConfig.HUDLessColor = ffxApiGetResourceDX12(hudless->GetResource(), GetFfxApiState(hudless->state));

            // Because of HudlessTransfer hudless will be always in SC format
            // Quick fix for typeless Hudless formats
            fgConfig.HUDLessColor.description.format = (FfxApiSurfaceFormat) ffxApiGetSurfaceFormatDX12(
                State::Instance().currentSwapchainDesc.BufferDesc.Format);

            // Reset of _paramHudless[fIndex] happens in DispatchCallback
            // as we might use it in Preset to remove hud from swapchain
        }
        else
        {
            fgConfig.HUDLessColor = FfxApiResource({});
        }
    }

    FfxApiProxy::D3D12_Configure(&_swapChainContext, &uiDesc.header);

    if (fgConfig.HUDLessColor.resource != nullptr)
    {
        static auto localLastHudlessFormat = (FfxApiSurfaceFormat) fgConfig.HUDLessColor.description.format;
        _lastHudlessFormat = (FfxApiSurfaceFormat) fgConfig.HUDLessColor.description.format;

        if (localLastHudlessFormat != _lastHudlessFormat)
        {
            state.fgChanged = true;
            state.scChanged = true;
            LOG_DEBUG("HUDLESS format changed, triggering FG reinit");
        }

        localLastHudlessFormat = _lastHudlessFormat;
    }

    fgConfig.frameGenerationEnabled = _isActive;
    fgConfig.flags = 0;

    if (config->FGDebugView.value_or_default())
        fgConfig.flags |= FFX_FRAMEGENERATION_FLAG_DRAW_DEBUG_VIEW;

    if (config->FGDebugTearLines.value_or_default())
        fgConfig.flags |= FFX_FRAMEGENERATION_FLAG_DRAW_DEBUG_TEAR_LINES;

    if (config->FGDebugResetLines.value_or_default())
        fgConfig.flags |= FFX_FRAMEGENERATION_FLAG_DRAW_DEBUG_RESET_INDICATORS;

    if (config->FGDebugPacingLines.value_or_default())
        fgConfig.flags |= FFX_FRAMEGENERATION_FLAG_DRAW_DEBUG_PACING_LINES;

    fgConfig.allowAsyncWorkloads = config->FGAsync.value_or_default();

    // if (state.activeFgInput != FGInput::Upscaler)
    {
        // use swapchain buffer info
        DXGI_SWAP_CHAIN_DESC scDesc1 {};
        bool hasSwapChainDesc = _swapChain->GetDesc(&scDesc1) == S_OK;

        int bufferWidth = hasSwapChainDesc ? scDesc1.BufferDesc.Width : 0;
        int bufferHeight = hasSwapChainDesc ? scDesc1.BufferDesc.Height : 0;

        int defaultLeft = 0;
        int defaultTop = 0;
        int defaultWidth = 0;
        int defaultHeight = 0;

        defaultLeft = static_cast<int>(hasSwapChainDesc ? (bufferWidth - _interpolationWidth[fIndex]) / 2 : 0);
        defaultTop = hasSwapChainDesc ? (bufferHeight - _interpolationHeight[fIndex]) / 2 : 0;
        defaultWidth = static_cast<int>(_interpolationWidth[fIndex]);
        defaultHeight = _interpolationHeight[fIndex];

        fgConfig.generationRect.left = config->FGRectLeft.value_or(_interpolationLeft[fIndex].value_or(defaultLeft));
        fgConfig.generationRect.top = config->FGRectTop.value_or(_interpolationTop[fIndex].value_or(defaultTop));
        fgConfig.generationRect.width = config->FGRectWidth.value_or(defaultWidth);
        fgConfig.generationRect.height = config->FGRectHeight.value_or(defaultHeight);
    }

    if (_reprojectionActive)
    {
        fgConfig.presentCallbackUserContext = this;
        fgConfig.presentCallback = [](ffxCallbackDescFrameGenerationPresent* params, void* pUserCtx) -> ffxReturnCode_t
        {
            FSRFG_Dx12* fsrFG = nullptr;

            if (pUserCtx != nullptr)
                fsrFG = reinterpret_cast<FSRFG_Dx12*>(pUserCtx);

            if (fsrFG != nullptr)
                return fsrFG->PresentCallback(params);

            return FFX_API_RETURN_ERROR;
        };
    }
    // else
    //{
    //     // Disables raw input hooks on destroy
    //     Util::DelayedDestroy(std::move(_reproject));
    // }

    fgConfig.frameGenerationCallbackUserContext = this;
    fgConfig.frameGenerationCallback = [](ffxDispatchDescFrameGeneration* params, void* pUserCtx) -> ffxReturnCode_t
    {
        FSRFG_Dx12* fsrFG = nullptr;

        if (pUserCtx != nullptr)
            fsrFG = reinterpret_cast<FSRFG_Dx12*>(pUserCtx);

        if (fsrFG != nullptr)
            return fsrFG->DispatchCallback(params);

        return FFX_API_RETURN_ERROR;
    };

    fgConfig.onlyPresentGenerated = state.fgOnlyGenerated;
    fgConfig.frameID = willDispatchFrame;
    fgConfig.swapChain = _swapChain;

    ffxReturnCode_t retCode = ConfigureInputs103(inputs, fgConfig);
    LOG_DEBUG("D3D12_Configure result: {0:X}, frame: {1}, fIndex: {2}", retCode, willDispatchFrame, fIndex);

    ffxConfigureDescGlobalDebug1 fgLogging = {};
    fgLogging.header.type = FFX_API_CONFIGURE_DESC_TYPE_GLOBALDEBUG1;
    fgLogging.fpMessage = &fgLogCallback;
    fgLogging.debugLevel = FFX_API_CONFIGURE_GLOBALDEBUG_LEVEL_VERBOSE;
    ffxReturnCode_t loggingRetCode = FfxApiProxy::D3D12_Configure(&_fgContext, &fgLogging.header);

    bool dispatchResult = false;
    if (retCode == FFX_API_RETURN_OK && _isActive)
    {
        ffxCreateBackendDX12Desc backendDesc {};
        backendDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;
        backendDesc.device = _device;

        ffxDispatchDescFrameGenerationPrepareCameraInfo dfgCameraData {};
        dfgCameraData.header.type = FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION_PREPARE_CAMERAINFO;
        dfgCameraData.header.pNext = &backendDesc.header;

        std::memcpy(dfgCameraData.cameraPosition, _cameraPosition[fIndex], 3 * sizeof(float));
        std::memcpy(dfgCameraData.cameraUp, _cameraUp[fIndex], 3 * sizeof(float));
        std::memcpy(dfgCameraData.cameraRight, _cameraRight[fIndex], 3 * sizeof(float));
        std::memcpy(dfgCameraData.cameraForward, _cameraForward[fIndex], 3 * sizeof(float));

        ffxDispatchDescFrameGenerationPrepare dfgPrepare {};
        dfgPrepare.header.type = FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION_PREPARE;

        // Hacky way but should do
        const float* cameraDataRaw = dfgCameraData.cameraPosition;
        bool cameraDataIsZeroed = std::all_of(cameraDataRaw, cameraDataRaw + 12, [](float v) { return v == 0.0f; });

        // Don't link the camera struct if it's just all zeros
        // Specifically the driver upgrade dll is looking at this and falling back to FSR 3 FG
        if (cameraDataIsZeroed)
            dfgPrepare.header.pNext = &backendDesc.header;
        else
            dfgPrepare.header.pNext = &dfgCameraData.header;

        if (!BeginPrepare103(fIndex)) { _configuredInputs103.reset(); return false; }
        if (!OrderInputsForPrepare103(inputs, fIndex))
        {
            CancelPrepare103(fIndex);
            _configuredInputs103.reset();
            return false;
        }

        dfgPrepare.commandList = _fgCommandList[fIndex];
        dfgPrepare.frameID = willDispatchFrame;
        dfgPrepare.flags = fgConfig.flags;

        {
            auto* velocity = &inputs->motion;
            if (velocity->GetResource())
            {
                LOG_DEBUG("Velocity resource: {:X}", (size_t) velocity->GetResource());
                dfgPrepare.motionVectors =
                    ffxApiGetResourceDX12(velocity->GetResource(), GetFfxApiState(velocity->state));
            }
            else
            {
                LOG_ERROR("Velocity is missing");
                CancelPrepare103(fIndex);
                _configuredInputs103.reset();
                return false;
            }
        }

        {
            auto* depth = &inputs->depth;

            if (depth->GetResource())
            {
                LOG_DEBUG("Depth resource: {:X}", (size_t) depth->GetResource());
                dfgPrepare.depth = ffxApiGetResourceDX12(depth->GetResource(), GetFfxApiState(depth->state));
            }
            else
            {
                LOG_ERROR("Depth is missing");
                CancelPrepare103(fIndex);
                _configuredInputs103.reset();
                return false;
            }

            if (state.currentFeature && state.activeFgInput == FGInput::Upscaler)
                dfgPrepare.renderSize = { state.currentFeature->RenderWidth(), state.currentFeature->RenderHeight() };
            else if (depth->GetResource())
                dfgPrepare.renderSize = { static_cast<uint32_t>(depth->width), depth->height };
            else
                dfgPrepare.renderSize = { dfgPrepare.depth.description.width, dfgPrepare.depth.description.height };
        }

        dfgPrepare.jitterOffset.x = _jitterX[fIndex];
        dfgPrepare.jitterOffset.y = _jitterY[fIndex];
        dfgPrepare.motionVectorScale.x = _mvScaleX[fIndex];
        dfgPrepare.motionVectorScale.y = _mvScaleY[fIndex];
        dfgPrepare.cameraFar = _cameraFar[fIndex];
        dfgPrepare.cameraNear = _cameraNear[fIndex];
        dfgPrepare.cameraFovAngleVertical = _cameraVFov[fIndex];

        dfgPrepare.frameTimeDelta = config->FTInput.value_or_default() == FrameTimeSource::Input
                                        ? (float) _ftDelta[fIndex]
                                        : static_cast<float>(state.lastFGFrameTime);

        dfgPrepare.viewSpaceToMetersFactor = _meterFactor[fIndex];

        const auto prepareList = reinterpret_cast<std::uintptr_t>(_fgCommandList[fIndex]);
        if (!FrameLifecycle::Dx12::Uses().KeepBatch(
                prepareList, FrameLifecycle::Dx12::Uses().Generation(prepareList),
                { inputs->depth.GetResource(), inputs->motion.GetResource() }))
        {
            CancelPrepare103(fIndex);
            _configuredInputs103.reset();
            return false;
        }
        retCode = FfxApiProxy::D3D12_Dispatch(&_fgContext, &dfgPrepare.header);
        LOG_DEBUG("D3D12_Dispatch result: {0}, frame: {1}, fIndex: {2}, commandList: {3:X}", retCode, willDispatchFrame,
                  fIndex, (size_t) dfgPrepare.commandList);

        if (retCode == FFX_API_RETURN_OK)
        {
            _waitingExecute[fIndex] = true;
            dispatchResult = ExecuteCommandList(fIndex);
            if (dispatchResult) dispatchResult = OrderPrepareForPresent103(fIndex);
        }
        else
            CancelPrepare103(fIndex, true);
    }

    if (!dispatchResult) _configuredInputs103.reset();

    if (config->FGUseMutexForSwapchain.value_or_default() && Mutex.getOwner() == 1)
    {
        LOG_TRACE("Releasing FG->Mutex: {}", Mutex.getOwner());
        Mutex.unlockThis(1);
    };

    return dispatchResult;
}

void InterpolateCameraBasis(const float cameraUp[3], const float cameraRight[3], const float cameraForward[3],
                            const float cameraPrevUp[3], const float cameraPrevRight[3],
                            const float cameraPrevForward[3], float t, float outUp[3], float outRight[3],
                            float outForward[3])
{
    t = std::clamp(t, 0.0f, 1.0f);

    const XMVECTOR up0 = XMVector3Normalize(XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(cameraUp)));
    const XMVECTOR right0 = XMVector3Normalize(XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(cameraRight)));
    const XMVECTOR forward0 = XMVector3Normalize(XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(cameraForward)));

    const XMVECTOR up1 = XMVector3Normalize(XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(cameraPrevUp)));
    const XMVECTOR right1 = XMVector3Normalize(XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(cameraPrevRight)));
    const XMVECTOR forward1 = XMVector3Normalize(XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(cameraPrevForward)));

    const XMMATRIX m0 =
        XMMatrixSet(XMVectorGetX(right0), XMVectorGetX(up0), XMVectorGetX(forward0), 0.0f, XMVectorGetY(right0),
                    XMVectorGetY(up0), XMVectorGetY(forward0), 0.0f, XMVectorGetZ(right0), XMVectorGetZ(up0),
                    XMVectorGetZ(forward0), 0.0f, 0.0f, 0.0f, 0.0f, 1.0f);

    const XMMATRIX m1 =
        XMMatrixSet(XMVectorGetX(right1), XMVectorGetX(up1), XMVectorGetX(forward1), 0.0f, XMVectorGetY(right1),
                    XMVectorGetY(up1), XMVectorGetY(forward1), 0.0f, XMVectorGetZ(right1), XMVectorGetZ(up1),
                    XMVectorGetZ(forward1), 0.0f, 0.0f, 0.0f, 0.0f, 1.0f);

    XMVECTOR q0 = XMQuaternionRotationMatrix(m0);
    XMVECTOR q1 = XMQuaternionRotationMatrix(m1);

    if (XMVectorGetX(XMVector4Dot(q0, q1)) < 0.0f)
        q1 = XMVectorNegate(q1);

    const XMVECTOR q = XMQuaternionSlerp(q0, q1, t);

    const XMMATRIX result = XMMatrixRotationQuaternion(q);

    const XMVECTOR right =
        XMVectorSet(XMVectorGetX(result.r[0]), XMVectorGetX(result.r[1]), XMVectorGetX(result.r[2]), 0.0f);
    const XMVECTOR up =
        XMVectorSet(XMVectorGetY(result.r[0]), XMVectorGetY(result.r[1]), XMVectorGetY(result.r[2]), 0.0f);
    const XMVECTOR forward =
        XMVectorSet(XMVectorGetZ(result.r[0]), XMVectorGetZ(result.r[1]), XMVectorGetZ(result.r[2]), 0.0f);

    XMStoreFloat3(reinterpret_cast<XMFLOAT3*>(outRight), right);
    XMStoreFloat3(reinterpret_cast<XMFLOAT3*>(outUp), up);
    XMStoreFloat3(reinterpret_cast<XMFLOAT3*>(outForward), forward);
}

ffxReturnCode_t FSRFG_Dx12::PresentCallback(ffxCallbackDescFrameGenerationPresent* params)
{
    LOG_TRACE("frameID: {}, isGeneratedFrame: {}", params->frameID, params->isGeneratedFrame);

    // It goes:
    // frame 1, generated true  so (0 -> 1)
    // frame 1, generated false
    // frame 2, generated true  so (1 -> 2)
    // frame 2, generated false

    auto fIndex = params->frameID % BUFFER_COUNT;
    auto cmdList = (ID3D12GraphicsCommandList*) params->commandList;

    std::lock_guard<std::mutex> callbackLock(_callbackResourceMutex);

    auto mouseDeltaSimToSim = InputCollection::getInstance().readSimsDelta(_frameCount);
    auto mouseDeltaSinceSim = InputCollection::getInstance().readDeltaSinceSim(_frameCount);
    LOG_DEBUG("pre mouseDeltaSinceSim: x:{}, y:{}", mouseDeltaSinceSim.x, mouseDeltaSinceSim.y);

    if (params->isGeneratedFrame)
    {
        _deltaSimToFake[fIndex] = { mouseDeltaSinceSim, Util::GetTimestamp() };

        _timeSinceSimStart = _deltaSimToFake[fIndex].second - mouseDeltaSinceSim.startTimestampNs;
        LOG_DEBUG("_timeSinceSimStart :{}", (float) _timeSinceSimStart / 1'000'000);

        mouseDeltaSimToSim = InputCollection::getInstance().readSimsDelta(_frameCount);
        mouseDeltaSinceSim = InputCollection::getInstance().readDeltaSinceSim(_frameCount - 1);

        // Half the motion already shown
        mouseDeltaSinceSim -= mouseDeltaSimToSim / 2;
    }
    else if (_deltaSimToFake[fIndex].second != 0)
    {
        // We ignore the read mouseDeltaSinceSim

        auto& deltaToPrevFake = _deltaSimToFake[fIndex];
        auto timeDiffPrev = (double) (deltaToPrevFake.second - deltaToPrevFake.first.startTimestampNs) / 1'000'000;
        auto timeDeltaFromFake = (double) (Util::GetTimestamp() - deltaToPrevFake.second) / 1'000'000;

        // we dont have mouse data for the "_ftDelta[fIndex] / 2" that happens after this function is called but
        // before the image is presented
        auto timeDiffCurrent = timeDiffPrev + _ftDelta[fIndex] / 2 - timeDeltaFromFake;
        // auto timeDiffCurrent = timeDiffPrev + _ftDelta[fIndex] / 2;

        double ratio = timeDiffCurrent / timeDiffPrev;
        mouseDeltaSinceSim *= ratio;
        // mouseDeltaSinceSim = deltaToPrevFake.first * ratio;

        _deltaSimToFake[fIndex].second = 0;
    }

    LOG_DEBUG("post mouseDeltaSinceSim: x:{}, y:{}", mouseDeltaSinceSim.x, mouseDeltaSinceSim.y);

    auto hudless = GetResource(FG_ResourceType::HudlessColor, (int) fIndex);
    auto depth = GetResource(FG_ResourceType::Depth, (int) fIndex);
    if (depth && depth->copy && hudless && hudless->copy)
    {
        if (_reproject.get() == nullptr)
        {
            _reproject = std::make_unique<Reproject_Dx12>("Reproject", _device);
        }

        if (_reproject->IsInit())
        {
            auto previousIndex = (fIndex + BUFFER_COUNT - 1) % BUFFER_COUNT;

            ReprojectionParams reprojectionParams {};

            FilloutData data {};
            data.diffThreshold = 0.01f;

            // TODO: change something about this
            // FSRFG calls PresentCallback quickly back to back
            // Maybe try creating a difference between fake frame's mouseDeltaSinceSim and real frame's
            // mouseDeltaSinceSim and using that
            data.mouseDeltaSinceSim = mouseDeltaSinceSim;
            data.mouseDeltaSimToSim = mouseDeltaSimToSim;

            data.screenWidth = (uint32_t) _interpolationWidth[fIndex];
            data.screenHeight = (uint32_t) _interpolationHeight[fIndex];
            data.invertedDepth = _constants.flags[FG_Flags::InvertedDepth];
            data.fakeFrame = params->isGeneratedFrame;

            data.cameraVFov = _cameraVFov[fIndex];
            data.cameraAspectRatio = _cameraAspectRatio[fIndex];

            if (params->isGeneratedFrame)
            {
                auto lerpDistance = 0.5f;

                // Half way between real frames
                // No cameraPrevForward, reprojection should skip trying to calibrate based on that frame
                InterpolateCameraBasis(_cameraUp[fIndex], _cameraRight[fIndex], _cameraForward[fIndex],
                                       _cameraUp[previousIndex], _cameraRight[previousIndex],
                                       _cameraForward[previousIndex], lerpDistance, data.cameraUp, data.cameraRight,
                                       data.cameraForward);

                // data.mouseDeltaSinceSim.x -= data.mouseDeltaSimToSim.x / 2;
                // data.mouseDeltaSinceSim.y -= data.mouseDeltaSimToSim.y / 2;
            }
            else
            {
                std::memcpy(data.cameraUp, _cameraUp[fIndex], 3 * sizeof(float));
                std::memcpy(data.cameraRight, _cameraRight[fIndex], 3 * sizeof(float));
                std::memcpy(data.cameraForward, _cameraForward[fIndex], 3 * sizeof(float));
                std::memcpy(data.cameraPrevForward, _cameraForward[previousIndex], 3 * sizeof(float));
            }

            _reproject->FilloutStruct(data, reprojectionParams);
            //_reproject->Dispatch(cmdList, reprojectionParams, (ID3D12Resource*) params->currentBackBuffer.resource,
            //                     GetD3D12State((FfxApiResourceState) params->currentBackBuffer.state), hudless->copy,
            //                     D3D12_RESOURCE_STATE_COPY_DEST, depth->copy, D3D12_RESOURCE_STATE_COPY_DEST);

            // Can be either a fake or real present
            auto backBufferState = GetD3D12State((FfxApiResourceState) params->currentBackBuffer.state);
            auto backBufferResource = (ID3D12Resource*) params->currentBackBuffer.resource;

            // Last real present
            auto realPresentState = D3D12_RESOURCE_STATE_COPY_DEST;
            auto realPresentResource = _resourceCopy[fIndex][FG_ResourceType::Color];

            auto output = (ID3D12Resource*) params->outputSwapChainBuffer.resource;
            const auto list = reinterpret_cast<std::uintptr_t>(cmdList);
            if (!FrameLifecycle::Dx12::Uses().KeepBatch(list, FrameLifecycle::Dx12::Uses().Generation(list),
                                                       { output }, {}, { output }))
                return FFX_API_RETURN_ERROR;
            if (!_reproject->Dispatch(cmdList, reprojectionParams, realPresentResource, realPresentState, backBufferResource,
                                 backBufferState, hudless->copy, D3D12_RESOURCE_STATE_COPY_DEST, depth->copy,
                                 D3D12_RESOURCE_STATE_COPY_DEST))
                return FFX_API_RETURN_ERROR;

            auto outputState = GetD3D12State((FfxApiResourceState) params->outputSwapChainBuffer.state);
            ResourceBarrier(cmdList, output, outputState, D3D12_RESOURCE_STATE_COPY_DEST);

            // GetCurrentBuffer already in D3D12_RESOURCE_STATE_COPY_SOURCE
            cmdList->CopyResource(output, _reproject->GetCurrentBuffer());

            ResourceBarrier(cmdList, output, D3D12_RESOURCE_STATE_COPY_DEST, outputState);
        }
    }

    return FFX_API_RETURN_OK;
}

ffxReturnCode_t FSRFG_Dx12::DispatchCallback(ffxDispatchDescFrameGeneration* params)
{
    if (!params) return FFX_API_RETURN_ERROR;
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation) { params->numGeneratedFrames = 0; return FFX_API_RETURN_ERROR; }
    std::unique_lock callbackLock(_callbackResourceMutex, std::try_to_lock);
    if (!callbackLock) { params->numGeneratedFrames = 0; return FFX_API_RETURN_ERROR; }
    std::shared_ptr<InputFrame103> inputs;
    if (!BindInputCallback103(params, inputs))
    {
        params->numGeneratedFrames = 0;
        return FFX_API_RETURN_ERROR;
    }
    const int fIndex = params->frameID % BUFFER_COUNT;
    auto cmdList = (ID3D12GraphicsCommandList*) params->commandList;

    auto& state = State::Instance();

    // Skipped while FG is off, the copy would be recreated right after ReleaseResourceCopies frees it
    if (cmdList && _reprojectionActive && Config::Instance()->IsFGEnabled())
    {
        // Save the original game image with UI for later so that we can compose back the UI
        ID3D12Resource* copyOutput = nullptr;
        auto type = FG_ResourceType::Color;

        if (_resourceCopy[fIndex].contains(type))
            copyOutput = _resourceCopy[fIndex].at(type);

        auto presentColorState = GetD3D12State((FfxApiResourceState) params->presentColor.state);
        auto presentColorResource = (ID3D12Resource*) params->presentColor.resource;

        if (!CopyResource(cmdList, presentColorResource, &copyOutput, presentColorState))
        {
            LOG_ERROR("{}, CopyResource error!", magic_enum::enum_name(type));
            params->numGeneratedFrames = 0;
            return FFX_API_RETURN_ERROR;
        }

        copyOutput->SetName(std::format(L"_resourceCopy[{}][{}]", fIndex, (UINT) type).c_str());

        _resourceCopy[fIndex][type] = copyOutput;

        LOG_TRACE("Made a copy: {:X} of presentColor", (size_t) copyOutput);

        // For reprojection we need to interpolate without UI
        auto hudlessResource = inputs->hudless.GetResource();
        auto hudlessState = inputs->hudless.state;
        if (hudlessResource)
        {
            ResourceBarrier(cmdList, presentColorResource, presentColorState, D3D12_RESOURCE_STATE_COPY_DEST);
            ResourceBarrier(cmdList, hudlessResource, hudlessState, D3D12_RESOURCE_STATE_COPY_SOURCE);

            cmdList->CopyResource(presentColorResource, hudlessResource);

            ResourceBarrier(cmdList, presentColorResource, D3D12_RESOURCE_STATE_COPY_DEST, presentColorState);
            ResourceBarrier(cmdList, hudlessResource, D3D12_RESOURCE_STATE_COPY_SOURCE, hudlessState);
        }
    }

    if (!Config::Instance()->FGSkipReset.value_or_default())
        params->reset = inputs->reset;
    else
        params->reset = 0;

    LOG_DEBUG("frameID: {}, commandList: {:X}, numGeneratedFrames: {}", params->frameID, (size_t) cmdList,
              params->numGeneratedFrames);

    // check for status
    if (!Config::Instance()->IsFGEnabled() || _fgContext == nullptr || state.scChanged)
    {
        LOG_WARN("Cancel async dispatch");
        params->numGeneratedFrames = 0;
    }

    // If fg is active but upscaling paused
    if ((state.currentFeature == nullptr && state.activeFgInput == FGInput::Upscaler) || state.fgChanged ||
        fIndex < 0 || !IsActive() || (state.currentFeature && state.currentFeature->FrameCount() == 0))
    {
        LOG_WARN("Upscaling paused! frameID: {}", params->frameID);
        params->numGeneratedFrames = 0;
    }

    auto scFormat = (FfxApiSurfaceFormat) params->presentColor.description.format;
    auto lhFormat = _lastHudlessFormat;
    auto uhFormat = _usingHudlessFormat;

    // if (_lastHudlessFormat != FFX_API_SURFACE_FORMAT_UNKNOWN && lhFormat != scFormat &&
    //     (_usingHudlessFormat == FFX_API_SURFACE_FORMAT_UNKNOWN || uhFormat != lhFormat))
    //{
    //     LOG_DEBUG("Hudless format doesn't match, hudless: {}, present: {}", (uint32_t) _lastHudlessFormat,
    //               params->presentColor.description.format);

    //    params->numGeneratedFrames = 0;
    //    _lastFrameId = params->frameID;

    //    state.fgChanged = true;
    //    state.scChanged = true;

    //    return FFX_API_RETURN_OK;
    //}

    static bool lastFGDisableHudless = Config::Instance()->FGDisableHudless.value_or_default();
    if (lastFGDisableHudless != Config::Instance()->FGDisableHudless.value_or_default())
    {
        lastFGDisableHudless = Config::Instance()->FGDisableHudless.value_or_default();

        // We can't just stop sending hudless if we have provided a hudless desc
        // Recreate FG if it was linked at creation
        if (_linkedHudlesDesc)
        {
            if (lastFGDisableHudless)
                _lastHudlessFormat = FFX_API_SURFACE_FORMAT_UNKNOWN;

            params->numGeneratedFrames = 0;

            state.fgChanged = true;
            state.scChanged = true;

            return FFX_API_RETURN_OK;
        }
    }

    bool applyHudCutoff = Config::Instance()->FGHudCutoff.value_or_default() > 0.0f ||
                          State::Instance().gameQuirks & GameQuirk::FSRFGHudlessMismatchFixup;

    if ((applyHudCutoff || State::Instance().fgHudlessCompare) && !lastFGDisableHudless)
    {
        auto presentWithHud = (ID3D12Resource*) params->presentColor.resource;
        auto hudlessResource = inputs->hudless.GetResource();
        auto hudlessState = inputs->hudless.state;

        if (presentWithHud && hudlessResource)
        {
            // Do not blindly trust the cached _device for callback helper creation
            ID3D12Device* callbackDevice = nullptr;
            HRESULT callbackDeviceResult = E_POINTER;

            if (cmdList != nullptr)
                callbackDeviceResult = cmdList->GetDevice(IID_PPV_ARGS(&callbackDevice));

            if (callbackDevice == nullptr && presentWithHud != nullptr)
                callbackDeviceResult = presentWithHud->GetDevice(IID_PPV_ARGS(&callbackDevice));

            if (callbackDevice == nullptr)
            {
                LOG_ERROR("FSRFG HUD helper failed to resolve callback D3D12 device: {:X}",
                          (UINT) callbackDeviceResult);
            }

            if (applyHudCutoff)
            {
                if (_hudCopy.get() == nullptr && callbackDevice != nullptr)
                {
                    _hudCopy = std::make_unique<HudCopy_Dx12>("HudCopy", callbackDevice);
                }

                if (auto hudCopy = _hudCopy.get(); hudCopy && hudCopy->IsInit())
                {
                    // In Cyberprank - DLSSG has noise issues, FSR FG has noise + vignetting
                    // In Death Stranding 2 - DLSSG has wrong colormapping it seems, FSR FG is fine
                    const bool isCyberpunk = State::Instance().gameQuirks[GameQuirk::CyberpunkHudlessState];
                    float hudDetectionThreshold = 0.03f;

                    if (isCyberpunk && State::Instance().activeFgInput != FGInput::FSRFG)
                        hudDetectionThreshold = 0.01f;

                    if (Config::Instance()->FGHudCutoff.value_or_default() > 0.0f)
                        hudDetectionThreshold = Config::Instance()->FGHudCutoff.value_or_default() / 10.0f;

                    if (!hudCopy->Dispatch(cmdList, hudlessResource, presentWithHud, hudlessState,
                                      GetD3D12State((FfxApiResourceState) params->presentColor.state),
                                      hudDetectionThreshold))
                    {
                        SAFE_RELEASE(callbackDevice);
                        params->numGeneratedFrames = 0;
                        return FFX_API_RETURN_ERROR;
                    }
                }
            }

            if (State::Instance().fgHudlessCompare)
            {
                if (hudlessResource != nullptr)
                {
                    if (_hudlessCompareCompute.get() == nullptr && callbackDevice != nullptr)
                    {
                        LOG_DEBUG("Creating HudlessCompareCompute on callback device {:X} (cached {:X})",
                                  (size_t) callbackDevice, (size_t) _device);
                        _hudlessCompareCompute = std::make_unique<HCC_Dx12>("HudlessCompareCompute", callbackDevice);
                    }

                    if (auto hudlessCompareCompute = _hudlessCompareCompute.get();
                        hudlessCompareCompute && hudlessCompareCompute->IsInit())
                    {
                        if (!hudlessCompareCompute->Dispatch(
                            cmdList, hudlessResource, presentWithHud, hudlessState,
                            GetD3D12State((FfxApiResourceState) params->presentColor.state)))
                        {
                            SAFE_RELEASE(callbackDevice);
                            params->numGeneratedFrames = 0;
                            return FFX_API_RETURN_ERROR;
                        }
                    }
                }
            }

            SAFE_RELEASE(callbackDevice);
        }
    }

    callbackLock.unlock();

    auto dispatchResult = FfxApiProxy::D3D12_Dispatch(&_fgContext, &params->header);
    LOG_DEBUG("D3D12_Dispatch result: {}, fIndex: {}", (UINT) dispatchResult, fIndex);

    return dispatchResult;
}

FSRFG_Dx12::~FSRFG_Dx12() { Shutdown(); }

bool FSRFG_Dx12::SetInterpolatedFrameCount(UINT interpolatedFrameCount) { return true; }

void* FSRFG_Dx12::FrameGenerationContext()
{
    LOG_DEBUG("");
    return (void*) _fgContext;
}

void* FSRFG_Dx12::SwapchainContext()
{
    LOG_DEBUG("");
    return _swapChainContext;
}

void FSRFG_Dx12::DestroyFGContext()
{
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation) return;
    _frameCount = 1;
    // _lastDispatchedFrame = 0;
    _version = feature_version { 0, 0, 0 };

    LOG_DEBUG("");

    Deactivate();

    if (_fgContext != nullptr)
    {
        const FSRInputUses103::Key closing { reinterpret_cast<std::uintptr_t>(_fgContext),
            FrameLifecycle::Dx12::Identity(_swapChain), _inputEpoch103, 0 };
        _configuredInputs103.reset();
        auto result = FfxApiProxy::D3D12_DestroyContext(&_fgContext, nullptr);

        if (!(State::Instance().isShuttingDown))
            LOG_INFO("D3D12_DestroyContext result: {0:X}", result);

        if (result != FFX_API_RETURN_OK) return;
        _inputUses103.ContextDestroyed(closing, true);
        _fgContext = nullptr;
        if (_inputEpoch103 != UINT64_MAX) ++_inputEpoch103;
    }

    ReleaseObjects();
}

bool FSRFG_Dx12::Shutdown()
{
    // Destruction cannot abandon a live callback's `this`. Wait for the current
    // adapter operation before entering the vendor; new callbacks are try-only.
    std::unique_lock operation(_sdkInputMutex103);
    Deactivate();

    if (_swapChainContext != nullptr)
    {
        if (!ReleaseSwapchain(_hwnd)) return false;
        State::Instance().currentFGSwapchain = nullptr;
    }
    else if (_fgContext != nullptr)
    {
        DestroyFGContext();
        if (_fgContext != nullptr) return false;
    }

    ReleaseObjects();

    return true;
}

bool FSRFG_Dx12::CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue,
                                         DXGI_SWAP_CHAIN_DESC* desc, IDXGISwapChain** swapChain)
{
    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;

    if (!CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &realFactory))
        realFactory = factory;

    if (!CheckForRealObject(__FUNCTION__, cmdQueue, (IUnknown**) &realQueue))
        realQueue = cmdQueue;

    ffxCreateContextDescFrameGenerationSwapChainNewDX12 createSwapChainDesc {};
    createSwapChainDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_NEW_DX12;
    createSwapChainDesc.dxgiFactory = realFactory;
    createSwapChainDesc.gameQueue = realQueue;
    createSwapChainDesc.desc = desc;
    createSwapChainDesc.swapchain = (IDXGISwapChain4**) swapChain;

    ffxCreateContextDescFrameGenerationSwapChainVersionDX12 versionDesc {};
    versionDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_VERSION_DX12;
    versionDesc.version = FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION;

    createSwapChainDesc.header.pNext = &versionDesc.header;

    auto result = FfxApiProxy::D3D12_CreateContext(&_swapChainContext, &createSwapChainDesc.header, nullptr);

    if (result == FFX_API_RETURN_OK)
    {
        _framePaceTuning.Reset();
        _gameCommandQueue = realQueue;
        _applicationCommandQueue103 = realQueue;
        _swapChain = *swapChain;
        _hwnd = desc->OutputWindow;
        ConfigureFramePaceTuning();

        return true;
    }

    return false;
}

bool FSRFG_Dx12::CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                          DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                          IDXGISwapChain1** swapChain)
{
    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;

    if (!CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &realFactory))
        realFactory = factory;

    if (!CheckForRealObject(__FUNCTION__, cmdQueue, (IUnknown**) &realQueue))
        realQueue = cmdQueue;

    ffxCreateContextDescFrameGenerationSwapChainForHwndDX12 createSwapChainDesc {};
    createSwapChainDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_FOR_HWND_DX12;
    createSwapChainDesc.fullscreenDesc = pFullscreenDesc;
    createSwapChainDesc.hwnd = hwnd;
    createSwapChainDesc.dxgiFactory = realFactory;
    createSwapChainDesc.gameQueue = realQueue;
    createSwapChainDesc.desc = desc;
    createSwapChainDesc.swapchain = (IDXGISwapChain4**) swapChain;

    ffxCreateContextDescFrameGenerationSwapChainVersionDX12 versionDesc {};
    versionDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATIONSWAPCHAIN_VERSION_DX12;
    versionDesc.version = FFX_FRAMEGENERATION_SWAPCHAIN_DX12_VERSION;

    createSwapChainDesc.header.pNext = &versionDesc.header;

    auto result = FfxApiProxy::D3D12_CreateContext(&_swapChainContext, &createSwapChainDesc.header, nullptr);

    if (result == FFX_API_RETURN_OK)
    {
        _framePaceTuning.Reset();
        _gameCommandQueue = realQueue;
        _swapChain = *swapChain;
        _applicationCommandQueue103 = realQueue;
        _hwnd = hwnd;
        ConfigureFramePaceTuning();

        return true;
    }

    return false;
}

bool FSRFG_Dx12::ReleaseSwapchain(HWND hwnd)
{
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation) return false;
    if (hwnd != _hwnd || _hwnd == NULL)
        return false;

    LOG_DEBUG("");

    if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
    {
        if (Mutex.getOwner() == 1)
        {
            LOG_WARN("Skipping Mutex we are already in ReleaseSwapchain");
            return true;
        }

        LOG_TRACE("Waiting Mutex 1, current: {}", Mutex.getOwner());
        Mutex.lock(1);
        LOG_TRACE("Accuired Mutex: {}", Mutex.getOwner());
    }

    MenuOverlayDx::CleanupRenderTarget(true, NULL);

    if (_fgContext != nullptr)
        DestroyFGContext();
    if (_fgContext != nullptr)
    {
        if (Config::Instance()->FGUseMutexForSwapchain.value_or_default()) Mutex.unlockThis(1);
        return false;
    }

    if (!State::Instance().isShuttingDown)
    {
        State::Instance().currentFGSwapchain = nullptr;

        if (_swapChainContext != nullptr)
        {
            auto result = FfxApiProxy::D3D12_DestroyContext(&_swapChainContext, nullptr);
            LOG_INFO("Destroy Ffx Swapchain Result: {}({})", result, FfxApiProxy::ReturnCodeToString(result));
        }

        _swapChainContext = nullptr;
        _framePaceTuning.Reset();
    }

    if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
    {
        LOG_TRACE("Releasing Mutex: {}", Mutex.getOwner());
        Mutex.unlockThis(1);
    }

    return true;
}

void FSRFG_Dx12::CreateContext(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_DEBUG("");
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation || _inputEpoch103 == UINT64_MAX) return;

    _constants = fgConstants;

    // Changing the format of the hudless resource requires a new context
    if (_fgContext != nullptr && (_lastHudlessFormat != _usingHudlessFormat))
    {
        DestroyFGContext();
        if (_fgContext != nullptr) return;
    }

    CreateObjects(device);

    if (_fgContext != nullptr)
    {
        ffxConfigureDescFrameGeneration m_FrameGenerationConfig = {};
        m_FrameGenerationConfig.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION;
        m_FrameGenerationConfig.frameGenerationEnabled = true;
        m_FrameGenerationConfig.swapChain = _swapChain;
        m_FrameGenerationConfig.presentCallback = nullptr;
        m_FrameGenerationConfig.HUDLessColor = FfxApiResource({});

        _configuredInputs103.reset();
        auto result = FfxApiProxy::D3D12_Configure(&_fgContext, &m_FrameGenerationConfig.header);
        if (result == FFX_API_RETURN_OK)
            _inputUses103.Overwritten({ reinterpret_cast<std::uintptr_t>(_fgContext),
                FrameLifecycle::Dx12::Identity(_swapChain), _inputEpoch103, 0 });

        _isActive = (result == FFX_API_RETURN_OK);

        LOG_DEBUG("Reactivate");

        return;
    }

    ffxQueryDescGetVersions versionQuery {};
    versionQuery.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
    versionQuery.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;
    versionQuery.device = device; // only for DirectX 12 applications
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

    ffxCreateBackendDX12Desc backendDesc {};
    backendDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;
    backendDesc.device = device;

    // Only gets linked if _lastHudlessFormat != FFX_API_SURFACE_FORMAT_UNKNOWN
    ffxCreateContextDescFrameGenerationHudless hudlessDesc {};
    hudlessDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION_HUDLESS;
    hudlessDesc.hudlessBackBufferFormat = _lastHudlessFormat;
    hudlessDesc.header.pNext = &backendDesc.header;

    ffxCreateContextDescFrameGeneration createFg {};
    createFg.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;

    // use swapchain buffer info
    DXGI_SWAP_CHAIN_DESC desc {};
    if ((_swapChain != nullptr && _swapChain->GetDesc(&desc) == S_OK) ||
        State::Instance().currentSwapchain->GetDesc(&desc) == S_OK)
    {
        createFg.displaySize = { desc.BufferDesc.Width, desc.BufferDesc.Height };

        if (fgConstants.displayWidth != 0 && fgConstants.displayHeight != 0)
            createFg.maxRenderSize = { fgConstants.displayWidth, fgConstants.displayHeight };
        else
            createFg.maxRenderSize = { desc.BufferDesc.Width, desc.BufferDesc.Height };
    }
    else
    {
        // this might cause issues
        createFg.displaySize = { fgConstants.displayWidth, fgConstants.displayHeight };
        createFg.maxRenderSize = { fgConstants.displayWidth, fgConstants.displayHeight };
    }

    _maxRenderWidth = createFg.maxRenderSize.width;
    _maxRenderHeight = createFg.maxRenderSize.height;

    createFg.flags = 0;

    if (fgConstants.flags & FG_Flags::Hdr)
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_HIGH_DYNAMIC_RANGE;

    if (fgConstants.flags & FG_Flags::InvertedDepth)
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DEPTH_INVERTED;

    if (fgConstants.flags & FG_Flags::JitteredMVs)
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_MOTION_VECTORS_JITTER_CANCELLATION;

    if ((fgConstants.flags & FG_Flags::DisplayResolutionMVs) &&
        !(State::Instance().gameQuirks & GameQuirk::ForceFGRenderSizeMVs))
    {
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS;
    }

    if (fgConstants.flags & FG_Flags::Async)
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_ASYNC_WORKLOAD_SUPPORT;

    if (fgConstants.flags & FG_Flags::InfiniteDepth)
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DEPTH_INFINITE;

    if (spdlog::default_logger()->level() == SPDLOG_LEVEL_TRACE)
        createFg.flags |= FFX_FRAMEGENERATION_ENABLE_DEBUG_CHECKING;

    createFg.backBufferFormat = ffxApiGetSurfaceFormatDX12(desc.BufferDesc.Format);

    if (_lastHudlessFormat != FFX_API_SURFACE_FORMAT_UNKNOWN)
    {
        _usingHudlessFormat = _lastHudlessFormat;
        _lastHudlessFormat = FFX_API_SURFACE_FORMAT_UNKNOWN;
        createFg.header.pNext = &hudlessDesc.header;
        _linkedHudlesDesc = true;
    }
    else
    {
        _usingHudlessFormat = FFX_API_SURFACE_FORMAT_UNKNOWN;
        createFg.header.pNext = &backendDesc.header;
        _linkedHudlesDesc = false;
    }

    {
        // Currently 0 is non-ML FG and 1 is ML FG
        if (Config::Instance()->FfxFGIndex.value_or_default() < 0 ||
            Config::Instance()->FfxFGIndex.value_or_default() >= State::Instance().ffxFGVersionIds.size())
            Config::Instance()->FfxFGIndex.set_volatile_value(0);

        ffxOverrideVersion override = { 0 };
        override.header.type = FFX_API_DESC_TYPE_OVERRIDE_VERSION;
        override.versionId = State::Instance().ffxFGVersionIds[Config::Instance()->FfxFGIndex.value_or_default()];

        if (_linkedHudlesDesc)
            hudlessDesc.header.pNext = &override.header;
        else
            backendDesc.header.pNext = &override.header;

        _version.parse_version(State::Instance().ffxFGVersionNames[Config::Instance()->FfxFGIndex.value_or_default()]);

        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
        ScopedSkipHeapCapture skipHeapCapture {};
        ffxReturnCode_t retCode = FfxApiProxy::D3D12_CreateContext(&_fgContext, &createFg.header, nullptr);

        LOG_INFO("D3D12_CreateContext result: {:X}", retCode);
        _isActive = (retCode == FFX_API_RETURN_OK);
        _lastDispatchedFrame = 0;
    }

    LOG_DEBUG("Create");
}

void FSRFG_Dx12::Activate()
{
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation) return;
    if (_fgContext != nullptr && _swapChain != nullptr && !_isActive)
    {
        ffxConfigureDescFrameGeneration fgConfig = {};
        fgConfig.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION;
        fgConfig.frameGenerationEnabled = true;
        fgConfig.swapChain = _swapChain;
        fgConfig.presentCallback = nullptr;
        fgConfig.HUDLessColor = FfxApiResource({});

        _configuredInputs103.reset();
        auto result = FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header);

        if (result == FFX_API_RETURN_OK)
        {
            _inputUses103.Overwritten({ reinterpret_cast<std::uintptr_t>(_fgContext),
                FrameLifecycle::Dx12::Identity(_swapChain), _inputEpoch103, 0 });
            _isActive = true;
            _lastDispatchedFrame = 0;
        }

        LOG_INFO("D3D12_Configure Enabled: true, result: {} ({})", magic_enum::enum_name((FfxApiReturnCodes) result),
                 (UINT) result);
    }
}

void FSRFG_Dx12::Deactivate()
{
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (!operation) return;
    if (_isActive)
    {
        auto fIndex = GetIndex();
        if (!SubmitUICommandList((UINT) fIndex))
            LOG_ERROR("Failed to submit UI commands while deactivating FSRFG");

        ffxReturnCode_t result = FFX_API_RETURN_ERROR;

        if (_fgContext != nullptr)
        {
            ffxConfigureDescFrameGeneration fgConfig = {};
            fgConfig.header.type = FFX_API_CONFIGURE_DESC_TYPE_FRAMEGENERATION;
            fgConfig.frameGenerationEnabled = false;
            fgConfig.swapChain = _swapChain;
            fgConfig.presentCallback = nullptr;
            fgConfig.HUDLessColor = FfxApiResource({});

            _configuredInputs103.reset();
            result = FfxApiProxy::D3D12_Configure(&_fgContext, &fgConfig.header);

            if (result == FFX_API_RETURN_OK)
            {
                _inputUses103.Overwritten({ reinterpret_cast<std::uintptr_t>(_fgContext),
                    FrameLifecycle::Dx12::Identity(_swapChain), _inputEpoch103, 0 });
                _isActive = false;
            }
        }
        else
        {
            LOG_DEBUG("No context to deactivate, just set  active to false");
            _isActive = false;
        }

        // _lastDispatchedFrame = 0;

        LOG_INFO("D3D12_Configure Enabled: false, result: {} ({})", magic_enum::enum_name((FfxApiReturnCodes) result),
                 (UINT) result);
    }
}

template <auto Flag> void CheckAndUpdateFlag(auto currentFlags, std::string_view flagName)
{
    static std::optional<bool> lastState;
    bool currentState = static_cast<bool>(currentFlags & Flag);

    if (lastState.has_value() && *lastState != currentState)
    {
        LOG_DEBUG("{} changed: {}", flagName, currentState);

        State::Instance().fgChanged = true;
        State::Instance().scChanged = true;
    }

    lastState = currentState;
}

void FSRFG_Dx12::EvaluateState(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_FUNC();

    OwnedLockGuard lock(Mutex, 555);

    _constants = fgConstants;

    if (!FfxApiProxy::IsFGReady())
        FfxApiProxy::InitFfxDx12();

    // If needed hooks are missing or XeFG proxy is not inited or FG swapchain is not created
    if (!FfxApiProxy::IsFGReady() || State::Instance().currentFGSwapchain == nullptr)
        return;

    if (State::Instance().isShuttingDown)
    {
        DestroyFGContext();
        return;
    }

    // DLSSG can update flags in eval, FSR FG requires context recreation for this
    CheckAndUpdateFlag<FG_Flags::Hdr>(fgConstants.flags, "HDR");
    CheckAndUpdateFlag<FG_Flags::InfiniteDepth>(fgConstants.flags, "Infinite Depth");
    CheckAndUpdateFlag<FG_Flags::InvertedDepth>(fgConstants.flags, "Inverted Depth");
    CheckAndUpdateFlag<FG_Flags::JitteredMVs>(fgConstants.flags, "Jittered MVs");
    CheckAndUpdateFlag<FG_Flags::DisplayResolutionMVs>(fgConstants.flags, "Display Resolution MVs");

    if (_maxRenderWidth != 0 && _maxRenderHeight != 0 && IsActive() && !IsPaused() &&
        (fgConstants.displayWidth > _maxRenderWidth || fgConstants.displayHeight > _maxRenderHeight))

    {
        State::Instance().fgChanged = true;
        State::Instance().scChanged = true;
    }

    // If FG Enabled from menu
    if (Config::Instance()->IsFGEnabled())
    {
        // If FG context is nullptr
        if (_fgContext == nullptr)
        {
            // Create it again
            CreateContext(device, fgConstants);

            // Pause for 10 frames
            UpdateTarget();
        }
        // If there is a change deactivate it
        else if (State::Instance().fgChanged)
        {
            Deactivate();

            // Pause for 10 frames
            UpdateTarget();

            // Destroy if Swapchain has a change destroy FG Context too
            if (State::Instance().scChanged)
                DestroyFGContext();
        }

        if (_fgContext != nullptr && State::Instance().activeFgInput == FGInput::Upscaler && !IsPaused() && !IsActive())
            Activate();
    }
    else
    {
        if (IsActive())
        {
            Deactivate();

            State::Instance().clearCapturedHudlesses = true;
            Hudfix_Dx12::ResetCounters();
            Hudfix_Dx11::ResetCounters();
        }

        ReleaseResourceCopies();
    }

    if (State::Instance().fgChanged)
    {
        LOG_DEBUG("FGchanged");

        State::Instance().fgChanged = false;

        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();

        // Pause for 10 frames
        UpdateTarget();

        // Release FG mutex
        if (Mutex.getOwner() == 2)
            Mutex.unlockThis(2);
    }

    State::Instance().scChanged = false;
}

void FSRFG_Dx12::ReleaseObjects()
{
    ReleasePresentCommandLists();
    {
        std::lock_guard callbackLock(_callbackResourceMutex);
        ReleasePrepareSlots103();
    }

    _renderUI.reset();
    _hudlessCompare.reset();
    _mvFlip.reset();
    _depthFlip.reset();

    ReleaseResourceCopies();
}

void FSRFG_Dx12::ReleaseResourceCopies()
{
    std::lock_guard<std::mutex> callbackLock(_callbackResourceMutex);

    for (size_t i = 0; i < BUFFER_COUNT; i++)
    {
        // Destructors defer the release of their buffers
        _hudlessTransfer[i].reset();
        _uiTransfer[i].reset();
        GpuCopyRetirement103::Retire(_hudlessCopyResource[i]);
    }

    _hudCopy.reset();
    _hudlessCompareCompute.reset();

    // Disables raw input hooks on destroy
    _reproject.reset();

    IFGFeature_Dx12::ReleaseResourceCopies();
}

bool FSRFG_Dx12::BeginPrepare103(int index)
{
    if (index < 0 || index >= BUFFER_COUNT || !_gameCommandQueue || !_fgCommandList[index] ||
        !_fgCommandAllocator[index] || _fgSlotUnavailable103[index] || _fgRecordingOpen103[index] ||
        _waitingExecute[index])
        return false;
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> recordingQueue = _gameCommandQueue;
    auto& uses = FrameLifecycle::Dx12::Uses();
    if ((_fgSubmittedUse103[index] && !uses.CompletedExecution(_fgSubmittedUse103[index])) ||
        !OwnedRecordingRoom103(_fgRetiredRecordings103[index]))
        return false;

    // Resetting a list ends replay; resetting its allocator additionally requires
    // every actual execution of the previous recording to have completed.
    if (FAILED(_fgCommandAllocator[index]->Reset()) ||
        FAILED(_fgCommandList[index]->Reset(_fgCommandAllocator[index], nullptr)))
    {
        _fgSlotUnavailable103[index] = true;
        return false;
    }
    _fgRecordingOpen103[index] = true;
    _fgSubmittedUse103[index].reset();
    const auto list = reinterpret_cast<std::uintptr_t>(_fgCommandList[index]);
    const auto generation = uses.Generation(list);
    if (!generation || !uses.KeepBatch(list, generation,
            {_fgCommandAllocator[index], _fgCommandList[index], recordingQueue.Get()}))
    {
        // No SDK command has been recorded; pressure can recover on a later frame.
        CancelPrepare103(index);
        return false;
    }
    _fgRecordingQueue103[index] = recordingQueue.Get();
    return true;
}

bool FSRFG_Dx12::CancelPrepare103(int index, bool sdkEntered)
{
    if (index < 0 || index >= BUFFER_COUNT || !_fgCommandList[index] || !_fgCommandAllocator[index])
        return false;
    _waitingExecute[index] = false;
    if (sdkEntered)
        _fgSlotUnavailable103[index] = true;
    if (_fgRecordingOpen103[index])
    {
        if (FAILED(_fgCommandList[index]->Close()))
        {
            _fgSlotUnavailable103[index] = true;
            return false;
        }
        _fgRecordingOpen103[index] = false;
        if (!EndOwnedRecording103(_fgCommandList[index], _fgCommandAllocator[index],
                                  _fgRetiredRecordings103[index]))
        {
            _fgSlotUnavailable103[index] = true;
            return false;
        }
    }
    _fgRecordingQueue103[index] = nullptr;
    return true;
}

bool FSRFG_Dx12::ExecuteCommandList(int index)
{
    if (index < 0 || index >= BUFFER_COUNT)
        return false;
    if (!_waitingExecute[index])
        return true;
    if (!_fgRecordingQueue103[index] || !_fgCommandList[index] || !_fgCommandAllocator[index] ||
        !_fgRecordingOpen103[index] || _fgSlotUnavailable103[index])
        return false;
    if (FAILED(_fgCommandList[index]->Close()))
    {
        _waitingExecute[index] = false;
        _fgSlotUnavailable103[index] = true;
        return false;
    }
    _fgRecordingOpen103[index] = false;
    auto& uses = FrameLifecycle::Dx12::Uses();
    const auto list = reinterpret_cast<std::uintptr_t>(_fgCommandList[index]);
    auto submitted = uses.CaptureRecording(list, uses.Generation(list));
    if (!submitted)
    {
        _waitingExecute[index] = false;
        _fgSlotUnavailable103[index] = true;
        return false;
    }
    // Capture before ECL: the real hook may submit synchronously and the reset
    // below removes this generation from address lookup.
    _fgSubmittedUse103[index] = std::move(submitted);
    LOG_DEBUG("Executing FG cmdList: {:X}", (size_t) _fgCommandList[index]);
    _fgRecordingQueue103[index]->ExecuteCommandLists(1, (ID3D12CommandList**) &_fgCommandList[index]);
    _fgRecordingQueue103[index] = nullptr;
    SetExecuted(index);
    const bool ended = EndOwnedRecording103(_fgCommandList[index], _fgCommandAllocator[index],
                                            _fgRetiredRecordings103[index]);
    if (!ended)
        _fgSlotUnavailable103[index] = true;
    // A failed Signal still means native ECL ran. Never resubmit those commands;
    // the retained token blocks allocator reuse until genuine queue recovery.
    return ended && uses.SingleExecutionPoint(_fgSubmittedUse103[index]).has_value();
}

bool FSRFG_Dx12::CreatePrepareSlot103(ID3D12Device* device, UINT index)
{
    if (!device || index >= BUFFER_COUNT)
        return false;
    if (_fgCommandAllocator[index] && _fgCommandList[index])
        return !_fgSlotUnavailable103[index];
    auto& uses = FrameLifecycle::Dx12::Uses();
    auto allocatorOwner = uses.ReserveOwner();
    auto listOwner = uses.ReserveOwner();
    if (!allocatorOwner || !listOwner)
    {
        uses.CancelOwner(allocatorOwner);
        uses.CancelOwner(listOwner);
        return false;
    }
    ID3D12CommandAllocator* allocator = nullptr;
    if (FAILED(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator))))
    {
        uses.CancelOwner(allocatorOwner);
        uses.CancelOwner(listOwner);
        return false;
    }
    allocator->SetName(std::format(L"_fgCommandAllocator[{}]", index).c_str());
    ReplaceWithRealObject(__FUNCTION__, allocator);
    // Both private reservations remain live and empty until these adoptions;
    // no other caller can cancel them or consume their capacity.
    uses.AdoptOwner(allocatorOwner, allocator);
    ID3D12GraphicsCommandList* list = nullptr;
    if (FAILED(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator, nullptr,
                                          IID_PPV_ARGS(&list))))
    {
        uses.ReleaseOwner(allocator);
        uses.CancelOwner(listOwner);
        return false;
    }
    list->SetName(std::format(L"_fgCommandList[{}]", index).c_str());
    ReplaceWithRealObject(__FUNCTION__, list);
    uses.AdoptOwner(listOwner, list);
    if (FAILED(list->Close()))
    {
        uses.ReleaseOwner(list);
        uses.ReleaseOwner(allocator);
        return false;
    }
    _fgCommandAllocator[index] = allocator;
    _fgCommandList[index] = list;
    _fgRecordingOpen103[index] = false;
    _fgSlotUnavailable103[index] = false;
    return true;
}

void FSRFG_Dx12::ReleasePrepareSlots103()
{
    auto& uses = FrameLifecycle::Dx12::Uses();
    for (UINT index = 0; index < BUFFER_COUNT; ++index)
    {
        auto* list = _fgCommandList[index];
        auto* allocator = _fgCommandAllocator[index];
        if (list && allocator)
        {
            if (_fgRecordingOpen103[index] && SUCCEEDED(list->Close()))
                _fgRecordingOpen103[index] = false;
            // Only our own list is discarded. The allocator is never reset at
            // teardown; outstanding execution references stay in the registry.
            if (!_fgRecordingOpen103[index] && SUCCEEDED(list->Reset(allocator, nullptr)))
                list->Close();
        }
        uses.ReleaseOwner(list);
        uses.ReleaseOwner(allocator);
        _fgCommandList[index] = nullptr;
        _fgCommandAllocator[index] = nullptr;
        SetExecuted(index);
        _fgRecordingOpen103[index] = false;
        _fgSlotUnavailable103[index] = false;
        _fgSubmittedUse103[index].reset();
        _fgRetiredRecordings103[index].clear();
    }
}

bool FSRFG_Dx12::SetResource(Dx12Resource* inputResource)
{
    if (inputResource == nullptr || inputResource->resource == nullptr ||
        (inputResource->type != FG_ResourceType::UIColor && (!IsActive() || IsPaused())))
    {
        return false;
    }

    // For late sent SL resources
    // we use provided frame index
    auto fIndex = inputResource->frameIndex;
    if (fIndex < 0)
        fIndex = GetIndex();
    if (fIndex < 0 || fIndex >= BUFFER_COUNT)
        return false;

    auto& type = inputResource->type;

    std::unique_lock<std::shared_mutex> lock(_resourceMutex[fIndex]);

    if (_frameResources[fIndex].contains(type) &&
        _frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow)
    {
        return false;
    }

    if (type == FG_ResourceType::HudlessColor)
    {
        if (Config::Instance()->FGDisableHudless.value_or_default())
            return false;

        if (!_noHudless[fIndex] && Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default() &&
            inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
        {
            return false;
        }
    }

    if (type == FG_ResourceType::UIColor && Config::Instance()->FGDisableUI.value_or_default())
        return false;

    if (inputResource->cmdList == nullptr && inputResource->validity == FG_ResourceValidity::ValidNow)
    {
        LOG_ERROR("{}, validity == ValidNow but cmdList is nullptr!", magic_enum::enum_name(type));
        return false;
    }

    _frameResources[fIndex][type] = {};
    auto fResource = &_frameResources[fIndex][type];
    fResource->type = type;
    fResource->state = inputResource->state;
    fResource->validity = inputResource->validity;
    fResource->resource = inputResource->resource;
    fResource->width = inputResource->width;
    fResource->height = inputResource->height;
    fResource->cmdList = inputResource->cmdList;
    fResource->frameIndex = fIndex;
    fResource->left = inputResource->left;
    fResource->top = inputResource->top;
    fResource->receipt = inputResource->receipt;
    fResource->copyProducer103 = inputResource->copyProducer103;

    auto willFlip = State::Instance().activeFgInput == FGInput::Upscaler &&
                    Config::Instance()->FGResourceFlip.value_or_default() &&
                    (fResource->type == FG_ResourceType::Velocity || fResource->type == FG_ResourceType::Depth);

    // Resource flipping
    if (willFlip && !FlipResource(fResource))
    {
        _frameResources[fIndex].erase(type);
        return false;
    }

    if (type == FG_ResourceType::UIColor)
    {
        // auto format = State::Instance().currentSwapchainDesc.BufferDesc.Format;

        // auto uiFormat = (FfxApiSurfaceFormat) ffxApiGetSurfaceFormatDX12(fResource->GetResource()->GetDesc().Format);
        // auto scFormat = (FfxApiSurfaceFormat) ffxApiGetSurfaceFormatDX12(format);

        // if (uiFormat == -1 || scFormat == -1 || uiFormat != scFormat)
        //{
        //     if (!UIFormatTransfer(fIndex, _device, GetUICommandList(fIndex), format, fResource))
        //     {
        //         LOG_WARN("Skipping UI resource due to format mismatch! UI: {}, swapchain: {}",
        //                  magic_enum::enum_name(uiFormat), magic_enum::enum_name(scFormat));

        //        _frameResources[fIndex][type] = {};
        //        return false;
        //    }
        //    else
        //    {
        //          fResource->validity = FG_ResourceValidity::UntilPresent;
        //    }
        //}

        // fResource->validity = FG_ResourceValidity::UntilPresent;
        _noUi[fIndex] = false;
    }
    else if (type == FG_ResourceType::Distortion)
    {
        _noDistortionField[fIndex] = false;
    }
    else if (type == FG_ResourceType::HudlessColor)
    {
        auto scFormat = State::Instance().currentSwapchainDesc.BufferDesc.Format;
        auto scFfxFormat =
            (FfxApiSurfaceFormat) ffxApiGetSurfaceFormatDX12(State::Instance().currentSwapchainDesc.BufferDesc.Format);

        auto resFormat = fResource->GetResource()->GetDesc().Format;
        _lastHudlessFormat = (FfxApiSurfaceFormat) ffxApiGetSurfaceFormatDX12(resFormat);

        if (_lastHudlessFormat != FFX_API_SURFACE_FORMAT_UNKNOWN && !CompareResourceFormats(resFormat, scFormat))
        {
            if (!HudlessFormatTransfer(fIndex, _device, scFormat, fResource))
            {
                LOG_WARN("Skipping hudless resource due to format mismatch! hudless: {}, swapchain: {}",
                         magic_enum::enum_name(_lastHudlessFormat), magic_enum::enum_name(scFfxFormat));

                _lastHudlessFormat = FFX_API_SURFACE_FORMAT_UNKNOWN;
                _frameResources[fIndex][type] = {};
                return false;
            }
            else
            {
                fResource->validity = FG_ResourceValidity::UntilPresent;
            }
        }

        _noHudless[fIndex] = false;
    }

    // For FSR FG we always copy ValidNow
    if (fResource->validity == FG_ResourceValidity::ValidButMakeCopy)
        fResource->validity = FG_ResourceValidity::ValidNow;

    fResource->validity = (fResource->validity != FG_ResourceValidity::ValidNow || willFlip)
                              ? FG_ResourceValidity::UntilPresent
                              : FG_ResourceValidity::ValidNow;

    // Copy ValidNow
    if (fResource->validity == FG_ResourceValidity::ValidNow)
    {
        ID3D12Resource* copyOutput = nullptr;

        if (_resourceCopy[fIndex].contains(type))
            copyOutput = _resourceCopy[fIndex].at(type);

        if (!CopyResource(inputResource->cmdList, inputResource->resource, &copyOutput, inputResource->state))
        {
            LOG_ERROR("{}, CopyResource error!", magic_enum::enum_name(type));
            return false;
        }

        copyOutput->SetName(std::format(L"_resourceCopy[{}][{}]", fIndex, (UINT) type).c_str());

        _resourceCopy[fIndex][type] = copyOutput;
        fResource->copy = copyOutput;
        fResource->state = D3D12_RESOURCE_STATE_COPY_DEST;
        fResource->RecordCopyReceipt(fResource->cmdList, FrameLifecycle::Dx12::Uses().Generation(
            reinterpret_cast<std::uintptr_t>(fResource->cmdList)));
        LOG_TRACE("Made a copy: {:X} of input: {:X}", (size_t) fResource->copy, (size_t) fResource->resource);
    }

    SetResourceReady(type, fIndex);

    LOG_TRACE("_frameResources[{}][{}]: {:X}", fIndex, magic_enum::enum_name(type), (size_t) fResource->GetResource());
    return true;
}

void FSRFG_Dx12::SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue)
{
    std::unique_lock operation(_sdkInputMutex103, std::try_to_lock);
    if (operation) _gameCommandQueue = queue;
}

void FSRFG_Dx12::CreateObjects(ID3D12Device* InDevice)
{
    if (!InDevice)
        return;
    _device = InDevice;

    LOG_DEBUG("");

    do
    {
        HRESULT result;

        // FG
        for (size_t i = 0; i < BUFFER_COUNT; i++)
        {
            // A partial allocation failure must remain retryable. Slot zero
            // existing does not prove that the other physical slots exist.
            if (!CreatePrepareSlot103(InDevice, static_cast<UINT>(i)))
                break;

            if (!_uiCommandAllocator[i])
            {
                _uiCommandListResetted[i] = false;
                _uiAllocatorFenceValues[i] = 0;
                result = InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,
                                                           IID_PPV_ARGS(&_uiCommandAllocator[i]));
                if (result != S_OK)
                {
                    LOG_ERROR("CreateCommandAllocators _uiCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                    break;
                }
                _uiCommandAllocator[i]->SetName(std::format(L"_uiCommandAllocator[{}]", i).c_str());
                ReplaceWithRealObject(__FUNCTION__, _uiCommandAllocator[i]);
            }
            if (!_uiCommandList[i])
            {
                result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _uiCommandAllocator[i], NULL,
                                                     IID_PPV_ARGS(&_uiCommandList[i]));
                if (result != S_OK)
                {
                    LOG_ERROR("CreateCommandList _uiCommandList[{}]: {:X}", i, (unsigned long) result);
                    break;
                }
                _uiCommandList[i]->SetName(std::format(L"_uiCommandList[{}]", i).c_str());
                ReplaceWithRealObject(__FUNCTION__, _uiCommandList[i]);
                if (FAILED(_uiCommandList[i]->Close()))
                {
                    SAFE_RELEASE(_uiCommandList[i]); // newly allocated, no SDK/recorded work
                    break;
                }
            }

            if (_uiFence == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_uiFence));
                if (FAILED(result))
                {
                    LOG_ERROR("Create UI fence failed: {:X}", (UINT) result);
                    break;
                }
            }

            if (_uiFenceEvent == nullptr)
            {
                _uiFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
                if (_uiFenceEvent == nullptr)
                {
                    LOG_ERROR("CreateEvent for UI fence failed");
                    break;
                }
            }

            if (!_scCommandAllocator[i])
            {
                _scSlotUnavailable[i] = false;
                _scAllocatorFenceValues[i] = 0;
                result = InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,
                                                           IID_PPV_ARGS(&_scCommandAllocator[i]));
                if (result != S_OK)
                {
                    LOG_ERROR("CreateCommandAllocators _scCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                    break;
                }
                _scCommandAllocator[i]->SetName(std::format(L"_scCommandAllocator[{}]", i).c_str());
                ReplaceWithRealObject(__FUNCTION__, _scCommandAllocator[i]);
            }
            if (!_scCommandList[i])
            {
                result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _scCommandAllocator[i], NULL,
                                                     IID_PPV_ARGS(&_scCommandList[i]));
                if (result != S_OK)
                {
                    LOG_ERROR("CreateCommandList _scCommandList[{}]: {:X}", i, (unsigned long) result);
                    break;
                }
                _scCommandList[i]->SetName(std::format(L"_scCommandList[{}]", i).c_str());
                ReplaceWithRealObject(__FUNCTION__, _scCommandList[i]);
                if (FAILED(_scCommandList[i]->Close()))
                {
                    SAFE_RELEASE(_scCommandList[i]); // newly allocated, no SDK/recorded work
                    break;
                }
            }

            if (_scFences[i] == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_scFences[i]));
                if (FAILED(result))
                {
                    LOG_ERROR("Create SC fence failed: {:X}", (UINT) result);
                    break;
                }
            }
        }

    } while (false);
}

bool FSRFG_Dx12::Present()
{
    auto fIndex = GetIndexWillBeDispatched();

    if (!SubmitUICommandList((UINT) fIndex))
        return false;

    SCRecording scCommands(*this, fIndex);
    if (Config::Instance()->FGDrawUIOverFG.value_or_default())
    {
        auto ui = GetResource(FG_ResourceType::UIColor, fIndex);
        if (ui)
        {
            if (FrameLifecycle::Dx12::Identity(_gameCommandQueue) !=
                    FrameLifecycle::Dx12::Identity(_applicationCommandQueue103) ||
                ((ui->copy || ui->copyProducer103) && !FrameLifecycle::Dx12::ProducerReadyForQueue103(
                    ui->copyProducer103, _gameCommandQueue)))
                return false;
            LOG_DEBUG("UI[{}] resource: {:X}, copy: {}", fIndex, (size_t) ui->resource, (size_t) ui->copy);
            if (_renderUI.get() == nullptr)
            {
                _renderUI = std::make_unique<RUI_Dx12>("RenderUI", _device,
                                                       Config::Instance()->FGUIPremultipliedAlpha.value_or_default());
            }
            else
            {
                if (Config::Instance()->FGUIPremultipliedAlpha.value_or_default() != _renderUI->IsPreMultipliedAlpha())
                {
                    LOG_INFO("UI premultiplied alpha changed, recreating RenderUI");
                    _renderUI = std::make_unique<RUI_Dx12>(
                        "RenderUI", _device, Config::Instance()->FGUIPremultipliedAlpha.value_or_default());
                }
                else if (_renderUI->IsInit())
                {
                    UINT recordingSlot;
                    auto commandList = scCommands.Get(&recordingSlot);
                    if (commandList == nullptr)
                        return false;
                    if (!_renderUI->Dispatch((IDXGISwapChain3*) _swapChain, commandList, ui->GetResource(), ui->state,
                                             recordingSlot, {}, scCommands.Resources()))
                    {
                        scCommands.CancelEmpty();
                        return false;
                    }
                    if (ui->copy) GpuCopyRetirement103::ObserveUses(ui->GetResource());
                }
            }
        }
        else if (!ui)
        {
            LOG_WARN("UI resource is nullptr");
        }
    }

    if (!scCommands.Submit())
        return false;

    if ((_fgFramePresentId - _lastFGFramePresentId) > 3 && IsActive() && !_waitingNewFrameData)
    {
        LOG_DEBUG("Pausing FG");
        Deactivate();
        _waitingNewFrameData = true;
        return false;
    }

    _fgFramePresentId++;

    return Dispatch();
}
