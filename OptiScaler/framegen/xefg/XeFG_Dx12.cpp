#include "pch.h"
#include <diagnostics/XeFgFallback116.h>
#include "XeFG_Dx12.h"
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <framegen/CameraPose.h>
#include <telemetry/MfgTelemetry.h>
#include <low_latency/LegacyLatency.h>
#include <misc/StageTiming103.h>
#include <misc/GpuCopyRetirement103.h>
#include <diagnostics/HostProgress.h>
#include <telemetry/LemmylevniMeasure.h>
#include <climits>

#include <hudfix/Hudfix_Dx11.h>
#include <hudfix/Hudfix_Dx12.h>

#include <menu/menu_overlay_dx.h>
#include <resource_tracking/ResTrack_dx12.h>

#include <hooks/Streamline_Hooks.h>
#include <magic_enum.hpp>

#include <DirectXMath.h>
#include <bit>
#include <cmath>

// Diagnostics only (Lemmylevni 1.4.7 A/B): the XeFG activation chain and the
// interpolation count's sources. Nothing here changes a decision.
namespace xefg_diag {
inline std::string lastState, lastActivate, lastCount;
inline double lastStateMs = 0.0, lastActivateMs = 0.0;
inline unsigned stateLines = 0, activateLines = 0, countLines = 0;
// On change, at most 400 lines; while unchanged, one line every 5 s.
inline bool Due(std::string& last, const std::string& now, double& lastMs, unsigned& lines)
{
    const double t = Util::MillisecondsNow();
    if (now != last)
    {
        last = now;
        lastMs = t;
        return ++lines <= 400;
    }
    if (t - lastMs >= 5000.0)
    {
        lastMs = t;
        return true;
    }
    return false;
}
} // namespace xefg_diag

using namespace DirectX;

// Unknown focus does not undo a known background transition. The root-window
// and process checks also work for a game-owned child presentation window.
static int DynamicGameWindowFocus(HWND window)
{
    if (window == nullptr || !IsWindow(window)) return -1;
    if (IsIconic(window)) return 0;
    const HWND foreground = GetForegroundWindow();
    if (foreground == nullptr) return -1;
    if (GetAncestor(foreground, GA_ROOT) == GetAncestor(window, GA_ROOT)) return 1;
    DWORD gamePid = 0, foregroundPid = 0;
    GetWindowThreadProcessId(window, &gamePid);
    GetWindowThreadProcessId(foreground, &foregroundPid);
    return gamePid != 0 && gamePid == foregroundPid ? 1 : 0;
}

// Interpolation count requested by the game's own frame generation setting, in XeFG's unit
// (interpolation count == multiplier - 1, the same convention as DLSSG.MultiFrameCount and
// sl::DLSSGOptions::numFramesToGenerate). Returns 0 when the game has not requested FG at all.
static int GameRequestedInterpolationCount()
{
    // Games that create DLSS-G through raw NGX report the count directly
    if (const int ngxCount = State::Instance().dlssgDetectedInterpolationCount; ngxCount > 0)
        return ngxCount;

    // Games that go through Streamline report it via slDLSSGSetOptions instead
    return StreamlineHooks::GameRequestedInterpolationCount();
}

void XeFG_Dx12::xefgLogCallback(const char* message, xefg_swapchain_logging_level_t level, void* userData)
{
    switch (level)
    {
    case XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG:
        spdlog::debug("XeFG Log: {}", message);
        return;

    case XEFG_SWAPCHAIN_LOGGING_LEVEL_INFO:
        spdlog::info("XeFG Log: {}", message);
        return;

    case XEFG_SWAPCHAIN_LOGGING_LEVEL_WARNING:
        spdlog::warn("XeFG Log: {}", message);
        return;

    default:
        spdlog::error("XeFG Log: {}", message);
        return;
    }
}

int XeFG_Dx12::QueryMaxInterpolationCount(ID3D12Device* device)
{
    if (device == nullptr || (XeFGProxy::Module() == nullptr && !XeFGProxy::InitXeFG()) ||
        XeFGProxy::D3D12CreateContext() == nullptr || XeFGProxy::GetProperties() == nullptr ||
        XeFGProxy::Destroy() == nullptr)
    {
        return 0;
    }

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    xefg_swapchain_handle_t context = nullptr;
    auto result = XeFGProxy::D3D12CreateContext()(device, &context);

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12CreateContext error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return 0;
    }

    // Only maxSupportedInterpolations is reported before swapchain init
    xefg_swapchain_properties_t props {};
    result = XeFGProxy::GetProperties()(context, &props);
    {
        using namespace Lemmylevni::Diagnostics::Stage103;
        NativeScope timing(Kind::ProviderDestroy, "XeFG.ProbeDestroy",
                           reinterpret_cast<std::uintptr_t>(context), Domain::XeFG);
        const auto destroyResult = XeFGProxy::Destroy()(context);
        timing.Returned(static_cast<std::uint32_t>(destroyResult), destroyResult >= 0);
    }

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("GetProperties error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return 0;
    }

    LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
    return static_cast<int>(props.maxSupportedInterpolations);
}

bool XeFG_Dx12::CanEnterSwapchainFactory(bool hasPublishedSwapchain) const
{
    return !_destroyCallInProgress.load(std::memory_order_acquire) &&
           (!_swapchainDestroyUncertain || (!hasPublishedSwapchain && !_swapChainContextReady));
}

bool XeFG_Dx12::PrepareSwapchainInitialization()
{
    // An uncertain initialized proxy requires explicit retirement. A partial
    // startup can retry its existing cleanup before allocating a fresh handle.
    return CanEnterSwapchainFactory(false) && (!_swapchainDestroyUncertain || DestroySwapchainContext());
}

bool XeFG_Dx12::CreateSwapchainContext(ID3D12Device* device)
{
    if (!PrepareSwapchainInitialization()) return false;

    // A new attempt replaces the previous startup diagnostic. Cleanup alone
    // must retain that failure so the menu can still explain the refusal.
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).ResetContext(reinterpret_cast<std::uintptr_t>(this));
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Dx9Host).ResetContext(reinterpret_cast<std::uintptr_t>(this));
    if (_swapChainContext != nullptr)
    {
        if (_swapChainContextReady)
            return true;
        // Failed rollback keeps the live SDK handle and its XeLL reference.
        // Retry destruction before a later attempt can allocate or reuse it.
        if (!DestroySwapchainContext() || _swapChainContext != nullptr)
        {
            PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
            return false;
        }
    }

    if (!XeFGProxy::InitXeFG())
    {
        LOG_ERROR("XeFG proxy can't find libxess_fg.dll!");
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    auto createResult = false;

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    do
    {
        auto result = XeFGProxy::D3D12CreateContext()(device, &_swapChainContext);

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS || _swapChainContext == nullptr)
        {
            LOG_ERROR("D3D12CreateContext error: {} ({})", magic_enum::enum_name(result), (UINT) result);
            // A rejected create has not transferred a valid SDK handle.
            _swapChainContext = nullptr;
            PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
            return false;
        }

        LOG_INFO("XeFG bağlamı oluşturuldu: toplam={}, önceki yıkım={}", ++_contextCreates, _contextDestroys.load());

        // Publication/resize epochs may retain the SDK handle. Only actual allocation starts a new ID history.
        static std::atomic<uint64_t> nextContextGeneration{0};
        auto previous=nextContextGeneration.load(std::memory_order_relaxed);
        while(previous!=UINT64_MAX && !nextContextGeneration.compare_exchange_weak(previous,previous+1,std::memory_order_relaxed)){}
        _sdkContextGeneration=previous==UINT64_MAX?0:previous+1;
        _streamlineStatusGeneration.fetch_add(1,std::memory_order_release);
        _sdkGeneration = SdkGeneration::Off;
        _sdkIdHighWatermark = 0; // Only a successfully allocated new SDK context resets used IDs.
        _framesToInterpolate = -1;
        LOG_INFO("XeFG context created");
        result = XeFGProxy::SetLoggingCallback()(_swapChainContext, XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG, xefgLogCallback,
                                                 nullptr);

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("SetLoggingCallback error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        }

        // XeFG reads the frames of the XeLL context it gets: the XeLL output's, or its own next to a Reflex or
        // AntiLag 2 output. Either stays valid until this context is destroyed.
        if (auto xellContext = InputCommon::acquire_xefg_xell(device); xellContext != nullptr)
        {
            _xefgXellAcquired = true;
            result = XeFGProxy::SetLatencyReduction()(_swapChainContext, xellContext);

            if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                LOG_ERROR("SetLatencyReduction error: {} ({})", magic_enum::enum_name(result), (UINT) result);
                DestroySwapchainContext();
                PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeLlInitialization);
                return false;
            }
        }
        else
        {
            LOG_ERROR("Couldn't create XeLL");
            DestroySwapchainContext();
            PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeLlInitialization);
            return false;
        }

        _swapChainContextReady = true;
        createResult = true;

    } while (false);

    return createResult;
}

const char* XeFG_Dx12::Name()
{
    static std::string nameBuffer;

    if (_maxInterpolationCount == 1 || _framesToInterpolate < 0)
    {
        nameBuffer = "XeFG";
    }
    else
    {
        auto count = _framesToInterpolate + 1;
        nameBuffer = "XeFG " + std::to_string(count) + "x";
    }

    return nameBuffer.c_str();
}

feature_version XeFG_Dx12::Version()
{
    if (XeFGProxy::InitXeFG())
    {
        auto ver = XeFGProxy::Version();
        return feature_version(ver.major, ver.minor, ver.patch);
    }

    return { 0, 0, 0 };
}

HWND XeFG_Dx12::Hwnd() { return _hwnd; }

bool XeFG_Dx12::DestroySwapchainContext()
{
    if (_destroyCallInProgress.exchange(true, std::memory_order_acq_rel)) return false;
    struct DestroyScope
    {
        std::atomic<bool>& busy;
        ~DestroyScope() { busy.store(false, std::memory_order_release); }
    } destroyScope { _destroyCallInProgress };

    ResetPresentState();

    LOG_DEBUG("");

    if (_swapChainContext != nullptr)
    {
        // Process-exit cleanup deliberately avoids the SDK. That is retention,
        // not successful teardown; a provider switch must not reuse this HWND.
        if (State::Instance().isShuttingDown)
            return false;
        const auto destroy = XeFGProxy::Destroy();
        if (destroy == nullptr)
            return false;

        // Keep ownership visible until the SDK has actually acknowledged the
        // destruction. Off and a temporarily hidden handle are not retirement.
        _swapchainDestroyUncertain = true;
        xefg_swapchain_result_t result;
        {
            using namespace Lemmylevni::Diagnostics::Stage103;
            NativeScope timing(Kind::ProviderDestroy, "XeFG.DestroySwapchainContext",
                               reinterpret_cast<std::uintptr_t>(_swapChainContext), Domain::XeFG);
            result = destroy(_swapChainContext);
            timing.Returned(static_cast<std::uint32_t>(result), result >= 0);
        }
        LOG_INFO("Destroy result: {} ({})", magic_enum::enum_name(result), (UINT) result);
        if (result < 0)
            return false;

        LOG_INFO("XeFG bağlamı kapatıldı: toplam={}, oluşturma={}, hareket={}, derinlik={}, format değişimi={}, eksik kılavuz={}, SDK sunulan ara kare={}, üretilen ara kare=desteklenmiyor",
                 ++_contextDestroys, _contextCreates.load(), static_cast<unsigned>(_motionFormat.load()),
                 static_cast<unsigned>(_depthFormat.load()), _guideFormatChanges.load(), _missingGuideFrames.load(),
                 _presentedInterpolations.load());
        State::Instance().slFGInputs.modernRetireContext(this,_sdkContextGeneration);
        ClearPublishedContext();
        _swapChainContext = nullptr;
        _swapChainContextReady = false;
        State::Instance().currentFGSwapchain = nullptr;

        // A new context starts at XeFG's maximum count, so Dispatch sets the configured one again. The D3D9
        // presenter makes its swapchain again after exclusive fullscreen or a window change.
        if (Config::Instance()->DlssNrPresent.value_or_default() ||
            State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx9wDx12)
            _framesToInterpolate = -1;
        // XeLL stays alive through failed/skipped destruction. A failed acquire
        // owns no XeLL reference and must not retire another retained owner.
        if (_xefgXellAcquired)
        {
            InputCommon::release_xefg_xell();
            _xefgXellAcquired = false;
        }
        _swapchainDestroyUncertain = false;
    }
    else
        ClearPublishedContext();

    return true;
}

xefg_swapchain_d3d12_resource_data_t XeFG_Dx12::GetResourceData(FG_ResourceType type, int index)
{
    if (index < 0)
    {
        index = GetIndex();
        LOG_WARN("GetResourceData called with -1 index, using current index: {}", index);
    }

    xefg_swapchain_d3d12_resource_data_t resourceParam = {};

    if (!_frameResources[index].contains(type))
    {
        LOG_WARN("Resource type not found: {} for index: {}", magic_enum::enum_name(type), index);
        return resourceParam;
    }

    auto fResource = &_frameResources[index].at(type);

    resourceParam.validity = (fResource->validity == FG_ResourceValidity::ValidNow)
                                 ? XEFG_SWAPCHAIN_RV_ONLY_NOW
                                 : XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT;

    resourceParam.resourceBase = { fResource->left, fResource->top };
    resourceParam.resourceSize = { static_cast<uint32_t>(fResource->width), fResource->height };
    resourceParam.pResource = fResource->GetResource();
    resourceParam.incomingState = fResource->state;

    switch (type)
    {
    case FG_ResourceType::Depth:
        resourceParam.type = XEFG_SWAPCHAIN_RES_DEPTH;
        break;

    case FG_ResourceType::HudlessColor:
        resourceParam.type = XEFG_SWAPCHAIN_RES_HUDLESS_COLOR;
        break;

    case FG_ResourceType::UIColor:
        resourceParam.type = XEFG_SWAPCHAIN_RES_UI;
        break;

    case FG_ResourceType::Velocity:
        resourceParam.type = XEFG_SWAPCHAIN_RES_MOTION_VECTOR;
        break;
    default:
        LOG_WARN("Unsupported resource type: {}", magic_enum::enum_name(type));
        return xefg_swapchain_d3d12_resource_data_t {};
    }

    return resourceParam;
}

bool XeFG_Dx12::CreateSwapchainInternal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                                        IDXGISwapChain** swapChain)
{
    if (!PrepareSwapchainInitialization()) return false;

    // A retained or newly allocated SDK handle is not yet a usable swapchain.
    // Keep activation blocked on every early return; only full initialization recovers it.
    _interpolationFailed = true;
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).ResetContext(reinterpret_cast<std::uintptr_t>(this));
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Dx9Host).ResetContext(reinterpret_cast<std::uintptr_t>(this));
    ResetPublishedState();

    if (_swapChainContext == nullptr || !_swapChainContextReady)
    {
        LOG_DEBUG("Creating swapchain context for the first time");

        // Final-image NR on D3D11 presents through a D3D12 device of its own, which is not currentD3D12Device.
        Microsoft::WRL::ComPtr<ID3D12Device> queueDevice;
        if (!Config::Instance()->DlssNrPresent.value_or_default())
            queueDevice = State::Instance().currentD3D12Device;
        else if (FAILED(cmdQueue->GetDevice(IID_PPV_ARGS(&queueDevice))))
            return false;
        if (queueDevice == nullptr)
            return false;

        if (!CreateSwapchainContext(queueDevice.Get()))
            return false;

        if (_swapChainContext == nullptr)
            return false;

        _maxInterpolationCount = 1; // a recreated context must not inherit an old capability query
        xefg_swapchain_properties_t props {};
        auto result = XeFGProxy::GetProperties()(_swapChainContext, &props);
        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _maxInterpolationCount = props.maxSupportedInterpolations;
            LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
        }
        else
        {
            LOG_ERROR("Can't get swapchain properties: {} ({})", magic_enum::enum_name(result), (UINT) result);
        }
    }

    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;

    if (!CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &realFactory))
        realFactory = factory;

    if (!CheckForRealObject(__FUNCTION__, cmdQueue, (IUnknown**) &realQueue))
        realQueue = cmdQueue;

    Microsoft::WRL::ComPtr<IDXGIFactory2> factory12;
    if (realFactory->QueryInterface(IID_PPV_ARGS(&factory12)) != S_OK)
        return false;


    HWND hwnd = desc->OutputWindow;
    DXGI_SWAP_CHAIN_DESC1 scDesc {};

    scDesc.AlphaMode = DXGI_ALPHA_MODE_IGNORE; // No info
    scDesc.BufferCount = desc->BufferCount;
    scDesc.BufferUsage = desc->BufferUsage;
    scDesc.Flags = desc->Flags;
    scDesc.Format = desc->BufferDesc.Format;
    scDesc.Height = desc->BufferDesc.Height;
    scDesc.SampleDesc = desc->SampleDesc;

    switch (desc->BufferDesc.Scaling)
    {
    case DXGI_MODE_SCALING_CENTERED:
        scDesc.Scaling = DXGI_SCALING_ASPECT_RATIO_STRETCH;
        break;

    case DXGI_MODE_SCALING_STRETCHED:
        scDesc.Scaling = DXGI_SCALING_STRETCH;
        break;

    case DXGI_MODE_SCALING_UNSPECIFIED:
        scDesc.Scaling = DXGI_SCALING_NONE;
        break;
    }

    scDesc.Stereo = false; // No info
    scDesc.SwapEffect = desc->SwapEffect;
    scDesc.Width = desc->BufferDesc.Width;

    DXGI_SWAP_CHAIN_FULLSCREEN_DESC fsDesc {};
    fsDesc.RefreshRate = desc->BufferDesc.RefreshRate;
    fsDesc.Scaling = desc->BufferDesc.Scaling;
    fsDesc.ScanlineOrdering = desc->BufferDesc.ScanlineOrdering;
    fsDesc.Windowed = desc->Windowed;

    xefg_swapchain_d3d12_init_params_t params {};

    int intTarget = _maxInterpolationCount;

    // For old libxess_fg versions we use max to control interpolation count
    if (XeFGProxy::SetNumInterpolatedFrames() == nullptr)
        intTarget =
            Config::Instance()->FGInterpolationCount(Config::Instance()->FGXeFGInterpolationCount.value_or_default());

    if (intTarget < 1 || intTarget > _maxInterpolationCount)
    {
        LOG_WARN("Invalid XeFG interpolation count: {}, max count: {}", intTarget, _maxInterpolationCount);

        intTarget = 1;
    }

    if (_framesToInterpolate > intTarget)
        Config::Instance()->FGXeFGInterpolationCount.set_volatile_value(intTarget);

    if (Config::Instance()->ForceXeLL.value_or_default())
        params.maxInterpolatedFrames = 1;

    params.maxInterpolatedFrames = intTarget;
    _requestedInterpolations.store(intTarget, std::memory_order_release);

    params.initFlags = XEFG_SWAPCHAIN_INIT_FLAG_NONE;

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV;

    if (!Config::Instance()->FGUIPremultipliedAlpha.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;

    LOG_DEBUG("Inverted Depth: {}", Config::Instance()->FGXeFGDepthInverted.value_or_default());
    LOG_DEBUG("Jittered Velocity: {}", Config::Instance()->FGXeFGJitteredMV.value_or_default());
    LOG_DEBUG("High Res MV: {}", Config::Instance()->FGXeFGHighResMV.value_or_default());

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        _constants.flags |= FG_Flags::InvertedDepth;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        _constants.flags |= FG_Flags::JitteredMVs;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        _constants.flags |= FG_Flags::DisplayResolutionMVs;

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    xefg_swapchain_result_t result;
    result = XeFGProxy::D3D12InitFromSwapChainDesc()(_swapChainContext, hwnd, &scDesc, &fsDesc, realQueue, factory12.Get(),
                                                     &params);

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12InitFromSwapChainDesc error: {} ({:X})", magic_enum::enum_name(result), (UINT) result);
        Lemmylevni::XeFgFallback116::RecordError(static_cast<std::int32_t>(result));
        // A failed init may already own an internal swapchain on hwnd; destroy it so the window is free.
        if (_swapChainContext != nullptr && (!DestroySwapchainContext() || _swapChainContext != nullptr))
            LOG_ERROR("XeFG: half-initialised context could not be destroyed; the fallback swapchain may fail");
        ResetPublishedState();
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    // A new XeFG swapchain starts at its maximum interpolation count; the next dispatch sets the configured one.
    if (Config::Instance()->DlssNrPresent.value_or_default())
        _framesToInterpolate = -1;
    result = XeFGProxy::D3D12GetSwapChainPtr()(_swapChainContext, IID_PPV_ARGS(swapChain));
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12GetSwapChainPtr error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        Lemmylevni::XeFgFallback116::RecordError(static_cast<std::int32_t>(result));
        // A failed init may already own an internal swapchain on hwnd; destroy it so the window is free.
        if (_swapChainContext != nullptr && (!DestroySwapchainContext() || _swapChainContext != nullptr))
            LOG_ERROR("XeFG: half-initialised context could not be destroyed; the fallback swapchain may fail");
        ResetPublishedState();
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    // When forcing XeLL, always tell XeFG that FG is active, even tho we don't send anything
    if (State::Instance().activeFgInput == FGInput::ForceXeLL)
    {
        SetSdkEnabled(true);
    }

    _gameCommandQueue = realQueue;
    _applicationCommandQueue103 = realQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;
    // Preserve the conventions submitted by this successful local initialization.
    // The optional SDK query below can replace them with the actually applied flags.
    _slInputFlagsKnown = true;
    _slInputFlags = static_cast<uint32_t>(params.initFlags);
    _width = desc->BufferDesc.Width;
    _height = desc->BufferDesc.Height;
    PublishInitializedCapacity();
    _interpolationFailed = false;

    return true;
}

bool XeFG_Dx12::CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                         DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                         IDXGISwapChain1** swapChain)
{
    if (!PrepareSwapchainInitialization()) return false;

    // Match the legacy descriptor path: failed reinitialization must stay blocked.
    _interpolationFailed = true;
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).ResetContext(reinterpret_cast<std::uintptr_t>(this));
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Dx9Host).ResetContext(reinterpret_cast<std::uintptr_t>(this));
    ResetPublishedState();

    if (_swapChainContext == nullptr || !_swapChainContextReady)
    {
        // Final-image NR on D3D11 presents through a D3D12 device of its own, which is not currentD3D12Device.
        Microsoft::WRL::ComPtr<ID3D12Device> queueDevice;
        if (!Config::Instance()->DlssNrPresent.value_or_default())
            queueDevice = State::Instance().currentD3D12Device;
        else if (FAILED(cmdQueue->GetDevice(IID_PPV_ARGS(&queueDevice))))
            return false;
        if (queueDevice == nullptr)
            return false;

        if (!CreateSwapchainContext(queueDevice.Get()))
            return false;

        if (_swapChainContext == nullptr)
            return false;

        _maxInterpolationCount = 1; // a recreated context must not inherit an old capability query
        xefg_swapchain_properties_t props {};
        auto result = XeFGProxy::GetProperties()(_swapChainContext, &props);
        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _maxInterpolationCount = props.maxSupportedInterpolations;
            LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
        }
        else
        {
            LOG_ERROR("Can't get swapchain properties: {} ({})", magic_enum::enum_name(result), (UINT) result);
        }
    }

    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;

    if (!CheckForRealObject(__FUNCTION__, factory, (IUnknown**) &realFactory))
        realFactory = factory;

    if (!CheckForRealObject(__FUNCTION__, cmdQueue, (IUnknown**) &realQueue))
        realQueue = cmdQueue;

    Microsoft::WRL::ComPtr<IDXGIFactory2> factory12;
    if (realFactory->QueryInterface(IID_PPV_ARGS(&factory12)) != S_OK)
        return false;


    xefg_swapchain_d3d12_init_params_t params {};

    int intTarget = _maxInterpolationCount;

    // For old libxess_fg versions we use max to control interpolation count
    if (XeFGProxy::SetNumInterpolatedFrames() == nullptr)
        intTarget =
            Config::Instance()->FGInterpolationCount(Config::Instance()->FGXeFGInterpolationCount.value_or_default());

    if (intTarget < 1 || intTarget > _maxInterpolationCount)
    {
        LOG_WARN("Invalid XeFG interpolation count: {}, max count: {}", intTarget, _maxInterpolationCount);

        intTarget = 1;
    }

    if (_framesToInterpolate > intTarget)
        Config::Instance()->FGXeFGInterpolationCount.set_volatile_value(intTarget);

    if (Config::Instance()->ForceXeLL.value_or_default())
        params.maxInterpolatedFrames = 1;

    params.maxInterpolatedFrames = intTarget;
    _requestedInterpolations.store(intTarget, std::memory_order_release);

    params.initFlags = XEFG_SWAPCHAIN_INIT_FLAG_NONE;

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_JITTERED_MV;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV;

    if (!Config::Instance()->FGUIPremultipliedAlpha.value_or_default())
        params.initFlags |= XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA;

    LOG_DEBUG("Inverted Depth: {}", Config::Instance()->FGXeFGDepthInverted.value_or_default());
    LOG_DEBUG("Jittered Velocity: {}", Config::Instance()->FGXeFGJitteredMV.value_or_default());
    LOG_DEBUG("High Res MV: {}", Config::Instance()->FGXeFGHighResMV.value_or_default());

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        _constants.flags |= FG_Flags::InvertedDepth;

    if (Config::Instance()->FGXeFGJitteredMV.value_or_default())
        _constants.flags |= FG_Flags::JitteredMVs;

    if (Config::Instance()->FGXeFGHighResMV.value_or_default())
        _constants.flags |= FG_Flags::DisplayResolutionMVs;

    xefg_swapchain_result_t result;

    {
#ifndef DONT_USE_XMX
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX
        result = XeFGProxy::D3D12InitFromSwapChainDesc()(_swapChainContext, hwnd, desc, pFullscreenDesc, realQueue,
                                                         factory12.Get(), &params);
    }

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12InitFromSwapChainDesc error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        Lemmylevni::XeFgFallback116::RecordError(static_cast<std::int32_t>(result));
        // A failed init may already own an internal swapchain on hwnd; destroy it so the window is free.
        if (_swapChainContext != nullptr && (!DestroySwapchainContext() || _swapChainContext != nullptr))
            LOG_ERROR("XeFG: half-initialised context could not be destroyed; the fallback swapchain may fail");
        ResetPublishedState();
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    // A new XeFG swapchain starts at its maximum interpolation count; the next dispatch sets the configured one.
    if (Config::Instance()->DlssNrPresent.value_or_default())
        _framesToInterpolate = -1;
    result = XeFGProxy::D3D12GetSwapChainPtr()(_swapChainContext, IID_PPV_ARGS(swapChain));
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("D3D12GetSwapChainPtr error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        Lemmylevni::XeFgFallback116::RecordError(static_cast<std::int32_t>(result));
        // A failed init may already own an internal swapchain on hwnd; destroy it so the window is free.
        if (_swapChainContext != nullptr && (!DestroySwapchainContext() || _swapChainContext != nullptr))
            LOG_ERROR("XeFG: half-initialised context could not be destroyed; the fallback swapchain may fail");
        ResetPublishedState();
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    // When forcing XeLL, always tell XeFG that FG is active, even tho we don't send anything
    if (State::Instance().activeFgInput == FGInput::ForceXeLL)
    {
        SetSdkEnabled(true);
    }

    _gameCommandQueue = realQueue;
    _applicationCommandQueue103 = realQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;
    _slInputFlagsKnown = true;
    _slInputFlags = static_cast<uint32_t>(params.initFlags);
    _width = desc->Width;
    _height = desc->Height;
    PublishInitializedCapacity();
    _interpolationFailed = false;

    return true;
}

void XeFG_Dx12::CreateContext(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_DEBUG("");

    _device = device;
    CreateObjects(device);

    if (_fgContext == nullptr && _swapChainContext != nullptr)
    {
        _fgContext = _swapChainContext;
        _lastDispatchedFrame = 0;
    }

    if (_isActive)
    {
        LOG_INFO("FG context recreated while active, pausing");
        State::Instance().fgChanged = true;
        UpdateTarget();
        Deactivate();
    }
}

void XeFG_Dx12::Activate()
{
    if (_swapchainDestroyUncertain) return;
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return; }
    LOG_DEBUG("");

    auto currentFeature = State::Instance().currentFeature;
    bool nativeAA = false;
    if (State::Instance().activeFgInput == FGInput::Upscaler && currentFeature != nullptr)
        nativeAA = currentFeature->RenderWidth() == currentFeature->DisplayWidth();

    const bool finalImageFlow = Config::Instance()->DlssNrPresent.value_or_default() &&
                                State::Instance().activeFgInput == FGInput::Upscaler && currentFeature == nullptr;

    {
        const bool mvOk = IsLowResMV() || nativeAA || finalImageFlow ||
                          (State::Instance().gameQuirks & GameQuirk::ForceFGRenderSizeMVs) ||
                          Config::Instance()->FGXeFGIgnoreInitChecks.value_or_default();
        if (_interpolationFailed || _swapChainContext == nullptr || _fgContext == nullptr || !mvOk)
        {
            const auto line = std::format("XeFG diag: Activate did not enable: interpolationFailed={} swapchainContext={} "
                                          "fgContext={} alreadyActive={} motion-vector check={} (lowResMV={} nativeAA={} "
                                          "finalImage={} ignoreInitChecks={})",
                                          _interpolationFailed, _swapChainContext != nullptr, _fgContext != nullptr,
                                          _isActive, mvOk, IsLowResMV(), nativeAA, finalImageFlow,
                                          Config::Instance()->FGXeFGIgnoreInitChecks.value_or_default());
            if (xefg_diag::Due(xefg_diag::lastActivate, line, xefg_diag::lastActivateMs, xefg_diag::activateLines))
                LOG_INFO("{}", line);
        }
    }
    if (!_interpolationFailed && _swapChainContext != nullptr && _fgContext != nullptr && !_isActive &&
        (IsLowResMV() || nativeAA || finalImageFlow ||
         (State::Instance().gameQuirks & GameQuirk::ForceFGRenderSizeMVs) ||
         Config::Instance()->FGXeFGIgnoreInitChecks.value_or_default()))
    {
        auto result = SetSdkEnabled(true);

        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _isActive = true;
            _lastDispatchedFrame = 0;
            _generationOff = false;

            // FG back on: Dynamic MFG starts its averages over but keeps what it learned
            _dynamicCount.Restart();
            _dynamicCap.Resume();
        }

        LOG_INFO("SetEnabled: true, result: {} ({})", magic_enum::enum_name(result), (UINT) result);
    }
}

xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(bool enabled, bool* deferred)
{
    // Re-enabling cannot establish safe real-only forwarding after a failed
    // transition. Only an acknowledged Off or a fresh SDK context does that.
    if (deferred) *deferred = false;
    xefg::GenerationAccess::Lease change(&_generationAccess, xefg::GenerationAccess::Operation::Change);
    if (!change)
    {
        // The SDK has not seen this request. Keep admission retryable and
        // preserve the previous state, including an acknowledged Off.
        if (deferred) *deferred = true;
        return XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS;
    }
    if (enabled && _sdkGeneration == SdkGeneration::Uncertain)
        return XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED;
    auto requested = SdkGeneration::Off;
    if (enabled)
        requested = State::Instance().activeFgInput == FGInput::ForceXeLL ? SdkGeneration::LatencyOnly : SdkGeneration::On;
    const auto set = XeFGProxy::SetEnabled();
    _finalImageContinuity.ForgetResetSeed();
    _sdkGeneration = SdkGeneration::Uncertain;
    const auto result = _swapChainContext && set
        ? Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::SdkEnable,
            [&] { return set(_swapChainContext, enabled); })
        : XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED;
    if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        _sdkGeneration = requested;
    else
        State::Instance().fgChanged = true;
    return result;
}

bool XeFG_Dx12::PresentSafe(bool prepared) const
{
    if (_swapchainDestroyUncertain || _destroyCallInProgress.load()) return false;
    const auto generation = _sdkGeneration.load();
    if (generation == SdkGeneration::Off) return true;
    if (generation == SdkGeneration::Uncertain) return false;
    return prepared || (generation == SdkGeneration::LatencyOnly && State::Instance().activeFgInput == FGInput::ForceXeLL);
}

bool XeFG_Dx12::TryDeactivate()
{
    // This is an explicit cleanup boundary, not a cached local-state query.
    // Initialization/latency paths may have enabled the SDK while _isActive is false.
    if (_swapChainContext != nullptr && (State::Instance().isShuttingDown || !XeFGProxy::SetEnabled()))
    {
        _sdkGeneration = SdkGeneration::Uncertain;
        return false;
    }

    if ((_isActive || _waitingNewFrameData) && !SubmitUICommandList((UINT) GetIndex()))
    {
        if (_swapChainContext) _sdkGeneration = SdkGeneration::Uncertain;
        LOG_ERROR("Failed to submit UI commands while deactivating XeFG");
        return false;
    }

    if (_swapChainContext != nullptr)
    {
        const auto result = SetSdkEnabled(false);
        LOG_INFO("SetEnabled: false, result: {} ({})", magic_enum::enum_name(result), (UINT) result);
        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            return false;
    }

    _isActive = false;
    _generationOff = false;
    _waitingNewFrameData = false;
    return true;
}

void XeFG_Dx12::Deactivate()
{
    // Preserve the inactive hot path: don't repeatedly reset SDK history while
    // disabled. Explicit DestroyFGContext/Shutdown instead require fresh proof.
    if (_isActive || _waitingNewFrameData || _sdkGeneration == SdkGeneration::Uncertain)
        TryDeactivate();
}

void XeFG_Dx12::DestroyFGContext()
{
    // A void public interface must not hide failure by dropping its live alias.
    // Retain the context/resources so the caller can retry instead of recycling
    // resources still owned by an enabled provider.
    if (!TryDeactivate())
        return;

    _fgContext = nullptr;
    ReleaseObjects();
}

bool XeFG_Dx12::Shutdown()
{
    bool expected = false;
    if (!_shutdownInProgress.compare_exchange_strong(expected, true, std::memory_order_acq_rel))
        return false;
    struct ShutdownScope
    {
        std::atomic<bool>& busy;
        ~ShutdownScope() { busy.store(false, std::memory_order_release); }
    } shutdownScope { _shutdownInProgress };

    const auto refuseBeforeDestroy = [this] {
        ResetPresentState();
        return false;
    };

    // SDK destruction is intentionally skipped during process exit. Retention
    // cannot be reported as successful provider retirement.
    if (_swapChainContext != nullptr && State::Instance().isShuttingDown)
        return refuseBeforeDestroy();

    // A pending menu generation still owns its presentation resources. Keep
    // the provider intact until that cleanup can certify their retirement.
    if (FAILED(MenuOverlayDx::CleanupRenderTarget(true, NULL)))
        return refuseBeforeDestroy();

    // A partial startup context has no initialized proxy to disable. A live
    // proxy/FG alias requires explicit Off, even when local activity is false.
    if ((_fgContext != nullptr || _swapChain != nullptr) && !TryDeactivate())
        return refuseBeforeDestroy();

    if (!DestroySwapchainContext())
        return false;

    // SDK Off is not full shutdown. Local dependants are released only after
    // the context is gone. Caller-side GPU quiescence/proxy release still applies.
    _fgContext = nullptr;
    _swapChain = nullptr;
    _isActive = _generationOff = _waitingNewFrameData = false;
    ReleaseObjects();
    return true;
}

bool XeFG_Dx12::Dispatch(const xefg::FrameKey& key, const std::unique_lock<std::shared_mutex>& resourceLock)
{
    // The selected slot stays exclusively owned from Present UI work through
    // the SDK ID commit. A different slot's lock is not an admission token.
    if (key.ringIndex >= BUFFER_COUNT || !resourceLock.owns_lock() ||
        resourceLock.mutex() != &_resourceMutex[key.ringIndex]) return false;
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return false; }
    LOG_FUNC();

    const auto fIndex = key.ringIndex;
    const auto willDispatchFrame = key.sourceSerial;
    if (fIndex >= BUFFER_COUNT || key.epoch != _admissionEpoch ||
        !xefg::MandatoryReady(key, _admissionSlots[fIndex], _frameCount, BUFFER_COUNT) || WaitingExecution(fIndex))
        return false;
    _admissionSlots[fIndex].attempted = true;

    if (_interpolationFailed || _admissionFailed || !IsActive() || IsPaused())
        return false;

    if (!InputProducersReady103(key)) return false;

    LOG_DEBUG("_frameCount: {}, willDispatchFrame: {}, fIndex: {}", _frameCount, willDispatchFrame, fIndex);

    if (!_resourceReady[fIndex].contains(FG_ResourceType::Depth) ||
        !_resourceReady[fIndex].at(FG_ResourceType::Depth) ||
        !_resourceReady[fIndex].contains(FG_ResourceType::Velocity) ||
        !_resourceReady[fIndex].at(FG_ResourceType::Velocity))
    {
        LOG_WARN("Depth or Velocity is not ready, skipping");
        return false;
    }

    for (const auto type : { FG_ResourceType::HudlessColor, FG_ResourceType::UIColor })
    {
        const unsigned bit = type == FG_ResourceType::HudlessColor ? xefg::Hudless : xefg::UI;
        if (!(_admissionSlots[fIndex].tagged & bit)) continue;
        const auto& resource = _frameResources[fIndex].at(type);
        if (!ColorRegion(fIndex).Matches(resource.width, resource.height))
        { _admissionSlots[fIndex].poisoned = true; return false; }
    }

    // Optional absence/local validation failure is safe until an SDK tag exists.
    // An SDK failure or incompatible already-tagged resource poisons the ID.
    const auto admitOptional = [&](FG_ResourceType type, unsigned bit)
    {
        auto& slot = _admissionSlots[fIndex];
        if (!(slot.staged & bit) || (slot.tagged & bit)) return true;
        if (TagStoredResource(type, key)) return true;
        if (slot.poisoned) return false;
        slot.staged &= ~bit;
        return true;
    };
    if (!admitOptional(FG_ResourceType::HudlessColor, xefg::Hudless)) return false;
    if (XeFGProxy::SetUiCompositionState() != nullptr && !admitOptional(FG_ResourceType::UIColor, xefg::UI)) return false;

    auto& state = State::Instance();

    if (XeFGProxy::SetUiCompositionState() != nullptr &&
        Config::Instance()->FGXeFGUIComposition.value_or_default() != _uiComposition && IsUsingHudless(fIndex))
    {
        // To prevent XeLL issues
        LOG_DEBUG("UI Composition state changed {}, skipping rendering for 10 frames", _uiComposition);
        state.WAR_xefgRequestFGToggle = true;

        const bool requestedComposition = Config::Instance()->FGXeFGUIComposition.value_or_default();
        auto uiState = requestedComposition ? XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED : XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED;

#ifndef DONT_USE_XMX
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

        auto uiResult = XeFGProxy::SetUiCompositionState()(_swapChainContext, uiState);

        if (uiResult != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("SetUiCompositionState error: {} ({})", magic_enum::enum_name(uiResult), (UINT) uiResult);
            return false;
        }
        _uiComposition = requestedComposition;
    }

    if (XeFGProxy::SetNumInterpolatedFrames() != nullptr)
    {
        int targetCount = Config::Instance()->FGInterpolationCount(
            Config::Instance()->FGXeFGInterpolationCount.value_or_default());

        // No value set and not following the game through Streamline: games that create DLSS-G through raw NGX
        // report their multiplier directly. A game without an upscaler (NR without upscaling) has no multiplier to
        // follow, so auto is the setting's default, 2X (Lemmylevni 1.3; 3X before). Lemmylevni 1.3.1: the D3D9
        // presenter too. It kept two generated frames because XeFG had paced one generated frame per frame badly
        // there (about 50 ms per rendered frame at 1920x1080, against 18 ms with two); to be checked again.
        if (!Config::Instance()->FGFollowsGame() && !Config::Instance()->FGXeFGInterpolationCount.has_value())
        {
            if (const int gameCount = GameRequestedInterpolationCount(); gameCount > 0)
            {
                targetCount = gameCount;

                if (gameCount > _maxInterpolationCount)
                    LOG_WARN("Game requested interpolation count {} but max supported is {}, capping to max", gameCount,
                             _maxInterpolationCount);
            }
        }

        _requestedInterpolations.store(std::max(1, targetCount), std::memory_order_release);
        const int requestedForDiag = targetCount;
        targetCount = _capacity.Target(targetCount);
        {
            const auto& xeCount = Config::Instance()->FGXeFGInterpolationCount;
            const auto line = std::format(
                "XeFG diag: interpolation count: ini [XeFG] InterpolationCount={} -> setting {}, follows the game={} "
                "(game asks {}), requested {}, after capacity {} (max supported {}), Dynamic MFG={}, current {}",
                xeCount.has_value() ? std::to_string(xeCount.value()) : std::string("auto"),
                xeCount.value_or_default(), Config::Instance()->FGFollowsGame(), GameRequestedInterpolationCount(),
                requestedForDiag, targetCount, _maxInterpolationCount,
                Config::Instance()->FGXeFGDynamicMFG.value_or_default(), _framesToInterpolate);
            if (line != xefg_diag::lastCount && ++xefg_diag::countLines <= 400)
            {
                xefg_diag::lastCount = line;
                LOG_INFO("{}", line);
            }
        }

        // Dynamic MFG: the Frame Gen setting is the most interpolated frames, the count follows the real frame rate.
        // At 2X it switches between off and 2X.
        const bool dynamic =
            Config::Instance()->FGXeFGDynamicMFG.value_or_default() && !Config::Instance()->FGFollowsGame();
        const bool dynamicChange = dynamic && _dynamicActive;
        _dynamicSamples.SetCollecting(dynamic);

        if (dynamic)
        {
            const auto now = Util::MillisecondsNow();
            const auto target = DynamicTargetFps(now);
            const int count1 = _framesToInterpolate >= 1 ? std::min(_framesToInterpolate, targetCount) : targetCount;
            const int current = _generationOff ? 0 : count1;
            const auto refresh = DisplayRefreshFps(now);

            const auto& depth = _frameResources[fIndex].at(FG_ResourceType::Depth);
            const auto& motion = _frameResources[fIndex].at(FG_ResourceType::Velocity);
            _dynamicSamples.SetGeometry({reinterpret_cast<std::uintptr_t>(_swapChainContext),
                reinterpret_cast<std::uintptr_t>(_hwnd), depth.width, motion.width, depth.height, motion.height,
                depth.left, depth.top, motion.left, motion.top, _constants.displayWidth, _constants.displayHeight,
                state.realExclusiveFullscreen, targetCount});
            _dynamicSamples.SetFocus(DynamicGameWindowFocus(_hwnd));
            const auto input = _dynamicSamples.Take(now);
            if (input.resetAll) {
                _dynamicCount.Reset();
                _dynamicCap.Reset();
                _dynamicCapActive = false;
            } else if (input.resetTiming) {
                _dynamicCount.Restart();
                _dynamicCap.Restart();
            }

            // What the game waited in OptiScaler: the low latency / FPS limiter sleep and its last present (V-Sync,
            // a full queue)
            // Always drain these counters while Dynamic MFG runs, including in
            // the background or on failed SDK queries. A resumed frame must not
            // inherit waits accumulated while observations were unavailable.
            const double slept = InputCommon::take_sleep_ms();
            const double sleepMs = input.fresh && !input.resetAll && !input.resetTiming ? slept : 0.0;
            const double waitMs = sleepMs +
                (input.fresh && !input.resetAll && !input.resetTiming ? state.lastFGPresentMs : 0.0);
            const int rounding = std::clamp(Config::Instance()->FGXeFGRoundingDMFG.value_or_default(), 0, 2);
            const int minCount =
                Config::Instance()->FGXeFGDynamicAllow1X.value_or_default() || targetCount == 1 ? 0 : 1;

            // Use target as cap: every OptiScaler limiter holds the presented frame rate at the target
            // (FrameLimit::targetFps), the target is at most the FPS limit. Without 1X the cap needs 3X to choose from.
            const bool cap =
                Config::Instance()->FGXeFGTargetAsCapDMFG.value_or_default() && target > 0.0f && targetCount > 1;
            state.xefgDynamicCapFps = cap ? target : 0.0f;

            int count = current;

            if (cap)
            {
                // The lowest count that holds the cap: any shortfall steps up, no rounding band and no 1X
                if (!_dynamicCapActive)
                    _dynamicCap.Resume();

                if (input.fresh && !input.background)
                    count = _dynamicCap.Update({ now, state.lastFGFrameTime, sleepMs, target, targetCount, count1,
                                                  static_cast<double>(input.sdkQueuedFrames) });

                if (input.fresh && (count != current || now - _dynamicLogMs >= 5000.0))
                {
                    static constexpr const char* reasons[] = { "", "artır", "azalt", "azaltmayı dene", "geri al" };
                    const auto reason = _dynamicCap.LastReason();
                    const auto change = count != current ? std::format(" -> {}X", count + 1) : std::string();
                    const auto why = reason != XeFG_DynamicCap::Reason::None
                                         ? std::format(" ({})", reasons[(int) reason])
                                         : std::string();

                    // Changes at info level, the state every 5 s at debug level
                    spdlog::log(count != current ? spdlog::level::info : spdlog::level::debug,
                                __FUNCTION__ " Dinamik MFG {}X{}{}: SDK kuyruğu {:.1f} FPS, hedef sınırı {:.1f}, "
                                             "erişilebilir oyun hızı {:.1f} FPS, yeniden deneme beklemesi {:.0f} sn",
                                current + 1, change, why, _dynamicCap.PresentedFps(), target,
                                _dynamicCap.ReachableFps(), _dynamicCap.BackoffMs() / 1000.0);

                    _dynamicLogMs = now;
                }
            }
            else
            {
                // Coming back from the cap: start the averages over, keep what was learned
                if (_dynamicCapActive)
                    _dynamicCount.Restart();

                if (input.fresh && !input.background)
                    count = _dynamicCount.Update({ now, state.lastFGFrameTime, waitMs, target, refresh,
                                                   Config::Instance()->FramerateLimit.value_or_default(), targetCount,
                                                   current, rounding, minCount, static_cast<double>(input.sdkQueuedFrames) });
            }

            _dynamicCapActive = cap;

            if (!cap && input.fresh && (count != current || now - _dynamicLogMs >= 5000.0))
            {
                static constexpr const char* reasons[] = { "", "artır", "azalt", "azaltmayı dene", "geri al", "kazanç yok, geri al" };
                static constexpr const char* roundings[] = { "en çok", "yaklaşık", "en az" };
                const auto reason = _dynamicCount.LastReason();
                const auto change = count != current ? std::format(" -> {}X", count + 1) : std::string();
                const auto why = reason != XeFG_DynamicCount::Reason::None ? std::format(" ({})", reasons[(int) reason])
                                                                           : std::string();

                // Changes at info level, the state every 5 s at debug level
                spdlog::log(count != current ? spdlog::level::info : spdlog::level::debug,
                            __FUNCTION__ " Dinamik MFG {}X{}{}: SDK kuyruğu {:.1f} FPS, hedef {:.1f} (ayar {:.1f}, "
                                         "yuvarlama {}, {}, yenileme {:.0f}), bir alt adım tahmini {:.1f}, bekleme {:.0f}%, "
                                         "öğrenilen kare maliyeti {:.2f} ms, yeniden deneme beklemesi {:.0f} sn",
                            current + 1, change, why, _dynamicCount.PresentedFps(), _dynamicCount.TargetFps(), target,
                            roundings[rounding], _dynamicCount.Uncapped() ? "sınır yok" : "sınırlı", refresh,
                            _dynamicCount.LowerFps(), _dynamicCount.WaitShare() * 100.0, _dynamicCount.FrameCostMs(),
                            _dynamicCount.BackoffMs() / 1000.0);

                _dynamicLogMs = now;
            }

            // 1X: frame generation off. XeFG keeps its count, so nothing is rebuilt, and turns back on in microseconds;
            // its first frame after that has no history and shows the real frame alone.
            if (input.fresh && !input.background && (count == 0) != _generationOff)
                SetGenerationOff(count == 0);

            targetCount = count >= 1 ? count : count1;
        }
        else if (_dynamicActive)
        {
            _dynamicCount.Reset();
            _dynamicCap.Reset();
            _dynamicCapActive = false;
        }

        // Leaving dynamic 1X may collide with a live display. The confirmed
        // generation state retains the manual On request for the next dispatch.
        if (!dynamic && _generationOff && !_admissionFailed)
            SetGenerationOff(false);

        // The cap is set every frame Dynamic runs, also a new FG context mustn't inherit it
        if (!dynamic)
            state.xefgDynamicCapFps = 0.0f;

        _dynamicActive = dynamic;

        if (_framesToInterpolate != targetCount)
        {
            LOG_INFO("Interpolation count changed {} -> {}", _framesToInterpolate, targetCount);

#ifndef DONT_USE_XMX
            ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

            auto intResult = XeFGProxy::SetNumInterpolatedFrames()(_swapChainContext, targetCount);

            if (intResult != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                LOG_ERROR("SetNumInterpolatedFrames error: {} ({})", magic_enum::enum_name(intResult),
                          (UINT) intResult);
                if (intResult != XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT)
                {
                    // The public SDK contract disables FG on these errors and requires swapchain reinit.
                    // fgChanged alone only toggles the existing context: keep it inactive until a new one exists.
                    _interpolationFailed = true;
                    state.fgChanged = true;
                    state.WAR_xefgRequestFGToggle = false;
                    UpdateTarget();
                    Deactivate();
                    LOG_ERROR("XeFG count change failed; frame generation waits for swapchain recreation");
                }
                return false;
            }
            _capacity.Applied(targetCount,true);
            // The bridge and Dynamic MFG apply the new count in place. Keep a
            // separately requested VSync/UI reset, even on a count change.
            if (!dynamicChange && !Util::IsDx9BridgeHost())
                state.WAR_xefgRequestFGToggle = true;
            LOG_INFO("XeFG diag: SetNumInterpolatedFrames({}) accepted; effective {}, FG toggle requested={} (Dynamic MFG change={})",
                     targetCount, _capacity.Effective(), state.WAR_xefgRequestFGToggle, dynamicChange);
            _framesToInterpolate = _capacity.Effective();
            _acceptedInterpolations.store(_framesToInterpolate, std::memory_order_release);
        }
    }

    if (_admissionFailed) return false;
    // Workaround for wrong frame limit
    if (state.WAR_xefgRequestFGToggle)
    {
        state.WAR_xefgRequestFGToggle = false;

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();
        return false;
    }

    if (!_haveHudless.has_value())
    {
        _haveHudless = IsUsingHudless(fIndex);
    }
    else
    {
        auto usingHudless = IsUsingHudless(fIndex);
        static auto version = Version();

        // SDK version 2.1.1 fixed this
        // https://github.com/intel/xess/issues/48
        if (version < feature_version { 1, 2, 2 } && _haveHudless.value() != usingHudless)
        {
            LOG_INFO("Hudless state changed {} -> {}, skipping rendering for 10 frames", _haveHudless.value(),
                     usingHudless);

            _haveHudless = usingHudless;
            state.fgChanged = true;
            UpdateTarget();
            Deactivate();

            return false;
        }
    }

    XeFGProxy::EnableDebugFeature()(_swapChainContext, XEFG_SWAPCHAIN_DEBUG_FEATURE_TAG_INTERPOLATED_FRAMES,
                                    Config::Instance()->FGXeFGDebugView.value_or_default(), nullptr);
    static bool lastOnlyFG = false;
    if (lastOnlyFG != state.fgOnlyGenerated)
    {
        lastOnlyFG = state.fgOnlyGenerated;
        XeFGProxy::EnableDebugFeature()(_swapChainContext, XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION,
                                        lastOnlyFG, nullptr);
    }

    xefg_swapchain_frame_constant_data_t constData = {};

    if (CameraPose::Usable(_cameraPosition[fIndex], _cameraRight[fIndex], _cameraUp[fIndex], _cameraForward[fIndex]))
    {
        const XMVECTOR right = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraRight[fIndex]));
        const XMVECTOR up = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraUp[fIndex]));
        const XMVECTOR forward = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraForward[fIndex]));
        const XMVECTOR pos = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraPosition[fIndex]));

        float x = -XMVectorGetX(XMVector3Dot(pos, right));
        float y = -XMVectorGetX(XMVector3Dot(pos, up));
        float z = -XMVectorGetX(XMVector3Dot(pos, forward));

        XMMATRIX view = { XMVectorSet(XMVectorGetX(right), XMVectorGetX(up), XMVectorGetX(forward), 0.0f),
                          XMVectorSet(XMVectorGetY(right), XMVectorGetY(up), XMVectorGetY(forward), 0.0f),
                          XMVectorSet(XMVectorGetZ(right), XMVectorGetZ(up), XMVectorGetZ(forward), 0.0f),
                          XMVectorSet(x, y, z, 1.0f) };

        memcpy(constData.viewMatrix, view.r, sizeof(view));
    }
    else
    {
        // Only the established OptiFG synthetic-camera route may use a nominal view.
        if (state.activeFgInput != FGInput::Upscaler) return false;
        const auto view = XMMatrixIdentity();
        memcpy(constData.viewMatrix, view.r, sizeof(view));
    }

    xefg::Projection projection {};
    const auto& slot = _admissionSlots[fIndex];
    auto nearPlane = _cameraNear[fIndex];
    auto farPlane = _cameraFar[fIndex];
    // Every input path hands over the FSR/OptiScaler convention: with reversed
    // depth the pair arrives swapped (near > far). Upscaler_Inputs does it in
    // GetCameraValues, the Streamline (DLSSG) route swaps after recovering the
    // planes from cameraViewToClip, FSR3/FfxApi inputs pass the game's own swapped
    // pair. Up to 1.3.x the projection came from XMMatrixPerspectiveFovLH, for
    // which a swapped pair *is* the reversed-Z matrix, so it never mattered.
    // BuildLhProjection takes physical distances in ascending order and applies
    // reversal from the initialized depth flag (the flag XeFG reads the depth
    // buffer with), so the order is normalized for every input. Converting only
    // the upscaler input rejected every reversed-Z frame of the DLSSG input
    // (Black Flag Resynced: "yakın=1800.2305, uzak=0.099999994, ters=true").
    if (nearPlane > farPlane)
        std::swap(nearPlane, farPlane);
    // An infinite far plane can arrive as +inf after the swap (1.3.x wrote it so).
    const bool farInfinite = (std::bit_cast<uint32_t>(farPlane) == 0x7f800000u);
    const xefg::ProjectionInput projectionInput { nearPlane, farPlane,
        _cameraVFov[fIndex], _cameraAspectRatio[fIndex], slot.reversed, slot.infinite || farInfinite };
    if (!xefg::BuildLhProjection(projectionInput, projection))
    {
        static std::atomic<unsigned> invalidProjectionReports { 0 };
        if (invalidProjectionReports.fetch_add(1, std::memory_order_relaxed) < 3)
            LOG_WARN("XeFG kamera reddedildi: yakın={}, uzak={}, görüş={}, en/boy={}, ters={}, sonsuz={}, giriş={}",
                     nearPlane, farPlane, projectionInput.fov, projectionInput.aspect,
                     slot.reversed, slot.infinite, static_cast<int>(state.activeFgInput));
        return false;
    }
    memcpy(constData.projectionMatrix, projection.data(), sizeof(constData.projectionMatrix));

    constData.jitterOffsetX = _jitterX[fIndex];
    constData.jitterOffsetY = _jitterY[fIndex];
    constData.motionVectorScaleX = _mvScaleX[fIndex];
    constData.motionVectorScaleY = _mvScaleY[fIndex];
    if (!xefg::Finite(constData.jitterOffsetX) || !xefg::Finite(constData.jitterOffsetY) ||
        std::abs(constData.jitterOffsetX) > 0.5f || std::abs(constData.jitterOffsetY) > 0.5f ||
        !xefg::Finite(constData.motionVectorScaleX) || !xefg::Finite(constData.motionVectorScaleY) ||
        constData.motionVectorScaleX == 0.f || constData.motionVectorScaleY == 0.f)
    {
        // The pinned SDK rejects a zero on either axis. Keep the application's
        // motion untouched. This real-only frame already had both mandatory
        // guides, so the next fresh source can rearm without another probe.
        if (SuppressAdmission())
            _probeCompleteSerial = _suppressedThrough;
        return false;
    }

    if (!Config::Instance()->FGSkipReset.value_or_default())
        constData.resetHistory = _reset[fIndex];
    else
        constData.resetHistory = false;

    // xefg_swapchain.h documents frameRenderTime as "time that was required to
    // render current frame in milliseconds", and the provider drives its generated
    // frame pacing with it.
    //
    // The value that should never be used for it is state.lastFGFrameTime, the
    // present to present delta (see FG_Hooks.cpp). It brackets the whole of the
    // previous present, the pacing included, so above 2X - where the provider
    // really does space the generated frames - it is self-referential: the frames
    // are asked to fill a period that only exists because they were asked to fill
    // it, and the real frame period settles at renderTime * (count + 1) rather
    // than coming down towards the time the game actually spends rendering. That
    // is where the input latency came from. XeFGPacing measures its own blocking,
    // so it can hand over the period with that taken back out.
    //
    // _ftDelta used to be tried first, on the understanding that nothing fills it
    // on this backend. Something does: Upscaler_Inputs_Dx12.cpp sets it to
    // State::Instance().lastFGFrameTime, so it is not a second source at all -
    // it is the same self-referential number under another name. Tried first, it
    // always won, RenderTimeMs() was never reached, and the report showed it:
    // `fed` came out equal to `real frame` on every line while `render-est` sat
    // far below both. Asking the pacing first is the whole fix; _ftDelta stays as
    // the fallback for any path that fills it with something else.
    auto frameRenderTime = XeFGPacing::RenderTimeMs();

    if (!(frameRenderTime > 0.0))
        frameRenderTime = _ftDelta[fIndex];

    if (!(frameRenderTime > 0.0))
        frameRenderTime = state.lastFGFrameTime;

    switch (Config::Instance()->FTInput.value_or_default())
    {
    case FrameTimeSource::Input:
        // No engine elapsed sample is proven by a paced display interval.
        constData.frameRenderTime = InputCommon::tv_cadence_profile() ? 0.0f : static_cast<float>(frameRenderTime);
        break;

    case FrameTimeSource::Opti:
        constData.frameRenderTime = static_cast<float>(state.lastFGFrameTime);
        break;

    case FrameTimeSource::Zero:
        constData.frameRenderTime = 0.0f;
        break;
    }

    // Report what the provider actually got, next to the period it came out of.
    // The two numbers together are what says whether the loop above is real.
    XeFGPacing::NoteFedFrameTime(constData.frameRenderTime);

    LOG_DEBUG("Reset: {}, Input FT: {}, Opti FT: {}, Set FT: {} ms, Opti Id: {}, Reflex Id: {}", _reset[fIndex],
              _ftDelta[fIndex], state.lastFGFrameTime, constData.frameRenderTime, _frameCount,
              State::Instance().reflexFrameId);

    const auto frameId = key.sdkId;
    const auto tagBackbuffer = [&]() -> bool
    {
        // When using Hudfix, we always copy hudless as swapchain size
        if (state.activeFgInput != FGInput::Upscaler)
        {
            const auto region = ColorRegion(fIndex);
            if (!region.width) return false;
            xefg_swapchain_d3d12_resource_data_t backbuffer = {};
            backbuffer.type = XEFG_SWAPCHAIN_RES_BACKBUFFER;
            backbuffer.validity = XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT;
            backbuffer.resourceBase = {region.left, region.top};
            backbuffer.resourceSize = {region.width, region.height};
            NoteSdkIdAttempt(frameId);
            const auto result = XeFGProxy::D3D12TagFrameResource()(_swapChainContext, nullptr, frameId, &backbuffer);
            if (result < XEFG_SWAPCHAIN_RESULT_SUCCESS) return false;
        }
        return true;
    };
    const bool committed = xefg::CommitPresentTags(tagBackbuffer,
        [&] { NoteSdkIdAttempt(frameId); return XeFGProxy::TagFrameConstants()(_swapChainContext, frameId, &constData) >= XEFG_SWAPCHAIN_RESULT_SUCCESS; },
        [&] { return XeFGProxy::SetPresentId()(_swapChainContext, frameId) >= XEFG_SWAPCHAIN_RESULT_SUCCESS; });
    if (!committed) { _admissionSlots[fIndex].poisoned = true; return false; }
    if (constData.resetHistory && _sdkGeneration == SdkGeneration::On)
        _finalImageContinuity.RecordSdkReset(key);
    _preparedFrame = key;
    _presentPrepared = true;

    LOG_DEBUG("Result: Ok");

    return true;
}

void* XeFG_Dx12::FrameGenerationContext() { return _fgContext; }

void* XeFG_Dx12::SwapchainContext() { return _swapChainContext; }

XeFG_Dx12::~XeFG_Dx12() { Shutdown(); }

bool XeFG_Dx12::SetInterpolatedFrameCount(UINT interpolatedFrameCount) { return true; }

void XeFG_Dx12::SetGenerationOff(bool off)
{
#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    // Only frame generation: OptiScaler's FG stays active and keeps dispatching, XeFG keeps its count
    bool deferred = false;
    const auto result = SetSdkEnabled(!off, &deferred);
    if (deferred) return;

    if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        _generationOff = off;
    else
    {
        _admissionFailed = _interpolationFailed = true;
        State::Instance().fgChanged = true;
        NoteAdmissionFailure(result, off ? "Dynamic MFG 1X off" : "Dynamic MFG 1X on");
    }

    LOG_INFO("Dinamik MFG 1X: kare üretimi {}, sonuç: {} ({})", off ? "kapalı" : "açık", magic_enum::enum_name(result),
             (UINT) result);
}

float XeFG_Dx12::DisplayRefreshFps(double nowMs)
{
    // The window can move to another display, look again every 2 seconds
    const HWND hwnd = _hwnd != nullptr ? _hwnd : State::Instance().currentSwapchainDesc.OutputWindow;

    if (hwnd != nullptr && (_refreshRate <= 0 || nowMs - _refreshCheckedMs >= 2000.0))
    {
        _refreshCheckedMs = nowMs;
        _refreshRate = Util::GetActiveRefreshRate(hwnd);
    }

    return (float) std::max(_refreshRate, 0);
}

float XeFG_Dx12::DynamicTargetFps(double nowMs)
{
    // OptiScaler's FPS limit counts the presented frames, a target above it can't be reached
    const auto limit = Config::Instance()->FramerateLimit.value_or_default();

    if (auto target = Config::Instance()->FGXeFGFramerateTargetDMFG.value_or_default(); target > 0.0f)
        return limit > 0.0f ? std::min(target, limit) : target;

    if (limit > 0.0f)
        return limit;

    // Just under the refresh rate (116 at 120 Hz), where a VRR display's frame cap sits
    const auto refresh = DisplayRefreshFps(nowMs);
    return refresh > 0.0f ? std::floor(refresh - refresh * refresh / 3600.0f) : 0.0f;
}

void XeFG_Dx12::EvaluateState(ID3D12Device* device, FG_Constants& fgConstants)
{
    LOG_FUNC();

    auto lock = Lemmylevni::Diagnostics::HostProgress::Call(
        Lemmylevni::Diagnostics::HostProgress::Phase::CoreFgLock,
        [&] { return OwnedLockGuard(Mutex, 555); });

    EvaluateStateUnderLock(device, fgConstants);
}

void XeFG_Dx12::ObserveMemoryBudget(ID3D12Device* device)
{
    const auto generation = _sdkContextGeneration.load(std::memory_order_acquire);
    if (!device || !generation || !_swapChainContextReady || _swapchainDestroyUncertain)
    {
        _memoryTelemetry.Invalidate();
        return;
    }

    const LUID luid = device->GetAdapterLuid();
    const auto identity = xefg::MemoryIdentity{ std::bit_cast<uint64_t>(luid), generation };
    const auto now = GetTickCount64();
    bool queried = false;
    _memoryTelemetry.Poll(identity, now, [&]() -> std::optional<xefg::MemoryUsage>
    {
        queried = true;
        ScopedSkipSpoofingGlobal realAdapter;
        Microsoft::WRL::ComPtr<IDXGIFactory4> factory;
        Microsoft::WRL::ComPtr<IDXGIAdapter3> adapter;
        if (FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) ||
            FAILED(factory->EnumAdapterByLuid(luid, IID_PPV_ARGS(&adapter))))
            return std::nullopt;

        DXGI_QUERY_VIDEO_MEMORY_INFO info {};
        if (FAILED(adapter->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &info)))
            return std::nullopt;
        return xefg::MemoryUsage{ info.Budget, info.CurrentUsage };
    });
    if (!queried)
        return;

    if (const auto usage = _memoryTelemetry.Read(identity, now))
        LOG_DEBUG("XeFG VRAM LOCAL: LUID={:016X} nesil={} bütçe={} B kullanım={} B",
                  identity.luid, generation, usage->budget, usage->usage);
    else
        LOG_DEBUG("XeFG VRAM LOCAL: LUID={:016X} nesil={} bütçe ve kullanım bilinmiyor", identity.luid, generation);
}

void XeFG_Dx12::EvaluateStateUnderLock(ID3D12Device* device, FG_Constants& fgConstants)
{

    auto& state = State::Instance();

    // If needed hooks are missing or XeFG proxy is not inited or FG swapchain is not created
    if (!XeFGProxy::InitXeFG() || state.currentFGSwapchain == nullptr)
        return;

    if (state.isShuttingDown)
    {
        DestroyFGContext();
        return;
    }

    ObserveMemoryBudget(device);
    _infiniteDepth = static_cast<bool>(fgConstants.flags & FG_Flags::InfiniteDepth);

    {
        const bool enabled = Config::Instance()->IsFGEnabled();
        // Frame numbers are left out of the change test (they move every frame); paused is in it.
        const auto key = std::format("enabled={} context={} active={} paused={} fgChanged={} swapchainChanged={} "
                                     "input={} interpolationFailed={} admissionFailed={} timeline owner={}",
                                     enabled, _fgContext != nullptr, IsActive(), IsPaused(), state.fgChanged,
                                     state.scChanged, magic_enum::enum_name(state.activeFgInput), _interpolationFailed,
                                     _admissionFailed, LegacyLatency::CheckTimelineOwner());
        if ((enabled || _isActive) &&
            xefg_diag::Due(xefg_diag::lastState, key, xefg_diag::lastStateMs, xefg_diag::stateLines))
            LOG_INFO("XeFG diag: EvaluateState {} frame={} target frame={}", key, _frameCount, _targetFrame);
    }

    // If FG Enabled from menu
    if (Config::Instance()->IsFGEnabled())
    {
        TryRecoverAdmission();
        // If FG context is nullptr
        if (_fgContext == nullptr)
        {
            // Create it again
            CreateContext(device, fgConstants);

            // Pause for 10 frames
            UpdateTarget();
        }
        // If there is a change deactivate it
        else if (state.fgChanged)
        {
            LOG_DEBUG("FGChanged");
            Deactivate();
            // A failed pause must not consume the requested reconfiguration.
            if (IsActive() || _sdkGeneration == SdkGeneration::Uncertain)
                return;

            // Pause for 10 frames
            UpdateTarget();

            // Destroy if Swapchain has a change destroy FG Context too
            if (state.scChanged)
            {
                LOG_INFO("XeFG bağlam yenileme nedeni: swapchain değişti");
                DestroyFGContext();
                // The void cleanup API retains its alias on failure. Keep the
                // change pending instead of pretending recreation completed.
                if (_fgContext != nullptr)
                    return;
            }
        }

        if (_fgContext != nullptr && State::Instance().activeFgInput == FGInput::Upscaler && !IsPaused() && !IsActive())
            Activate();
    }
    else
    {
        LOG_DEBUG("!FGEnabled");
        Deactivate();
        // Failed Off (or pending reactivation) is not permission to release
        // input resources. Keep the state flags so the next call can retry.
        if (IsActive() || _sdkGeneration == SdkGeneration::Uncertain)
            return;
        ReleaseResourceCopies();
        _depthInvert.reset();

        state.clearCapturedHudlesses = true;
        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();
    }

    if (state.fgChanged)
    {
        LOG_DEBUG("FGchanged");

        state.fgChanged = false;

        Hudfix_Dx12::ResetCounters();
        Hudfix_Dx11::ResetCounters();

        // Pause for 10 frames
        UpdateTarget();

        // The caller owns this lease through its remaining work (including the outer
        // Present for native final-image input). State changes must not release it.
    }

    state.scChanged = false;
}

void XeFG_Dx12::ReleaseObjects()
{
    ReleasePresentCommandLists();

    _renderUI.reset();
    _hudlessCompare.reset();
    _mvFlip.reset();
    _depthFlip.reset();
    _depthInvert.reset();

    ReleaseResourceCopies();
}

void XeFG_Dx12::CreateObjects(ID3D12Device* InDevice)
{
    _device = InDevice;

    if (_uiCommandAllocator[0] != nullptr)
        return;

    LOG_DEBUG("");

    do
    {
        HRESULT result;
        ID3D12CommandQueue* cmdQueue = nullptr;

        // FG
        for (size_t i = 0; i < BUFFER_COUNT; i++)
        {
            // Reset command list state
            _scSlotUnavailable[i] = false;
            _scAllocatorFenceValues[i] = 0;

            _uiCommandListResetted[i] = false;
            _uiAllocatorFenceValues[i] = 0;

            result =
                InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_uiCommandAllocator[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocators _uiCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                break;
            }

            _uiCommandAllocator[i]->SetName(std::format(L"_uiCommandAllocator[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _uiCommandAllocator[i]);

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _uiCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_uiCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _uiCommandList[i]->SetName(std::format(L"_uiCommandList[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _uiCommandList[i]);

            result = _uiCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_uiCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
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

            result =
                InDevice->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_scCommandAllocator[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocators _scCommandAllocator[{}]: {:X}", i, (unsigned long) result);
                break;
            }

            _scCommandAllocator[i]->SetName(std::format(L"_scCommandAllocator[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _scCommandAllocator[i]);

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _scCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_scCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _scCommandList[i]->SetName(std::format(L"_scCommandList[{}]", i).c_str());
            ReplaceWithRealObject(__FUNCTION__, _scCommandList[i]);

            result = _scCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_scCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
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

bool XeFG_Dx12::Present()
{
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return false; }
    _presentPrepared = false;
    UINT64 sourceSerial=0;
    const auto index=GetDispatchIndex(sourceSerial); // Exactly one selection for UI, resources and constants.
    if (index<0 || index>=BUFFER_COUNT) return false;
    xefg::FrameKey key;
    {
        std::shared_lock resourceLock(_resourceMutex[index]);
        key = _admissionSlots[index].key;
    }
    if (key.sourceSerial!=sourceSerial || key.epoch!=_admissionEpoch) return false;
    return Present(key);
}

bool XeFG_Dx12::Present(const xefg::FrameKey& key)
{
    _presentPrepared = false;
    const auto fIndex=key.ringIndex;
    if (fIndex >= BUFFER_COUNT) return false;
    // Producers hold this same lock across validation, copy preparation and
    // publication. Revalidate after acquiring it, before any selected UI work.
    std::unique_lock<std::shared_mutex> resourceLock(_resourceMutex[fIndex]);
    const auto& slot = _admissionSlots[fIndex];
    constexpr auto guides = xefg::Depth | xefg::Motion;
    if (key.epoch == _admissionEpoch && slot.key == key && (slot.staged & guides) != guides)
        _missingGuideFrames.fetch_add(1, std::memory_order_relaxed);
    if (key.epoch!=_admissionEpoch ||
        !xefg::MandatoryReady(key,_admissionSlots[fIndex],_frameCount,BUFFER_COUNT) ||
        _admissionSlots[fIndex].attempted || WaitingExecution(fIndex) || !RearmAdmission()) return false;
    LOG_DEBUG("fIndex: {}", fIndex);

    if (!SubmitUICommandList((UINT) fIndex))
        return false;

    if (!InputProducersReady103(key)) return false;

    SCRecording scCommands(*this, fIndex);
    if (Config::Instance()->FGDrawUIOverFG.value_or_default())
    {
        const auto uiEntry = _frameResources[fIndex].find(FG_ResourceType::UIColor);
        auto* ui = uiEntry == _frameResources[fIndex].end() ? nullptr : &uiEntry->second;
        if (ui && (ui->validity == FG_ResourceValidity::UntilPresent ||
                   ui->validity == FG_ResourceValidity::UntilPresentFromDispatch))
        {
            LOG_DEBUG("UI[{}] resource: {:X}, copy: {}", fIndex, (size_t) ui->resource, (size_t) ui->copy);
            const bool premultiplied = _admissionSlots[fIndex].uiPremultiplied;
            if (!_renderUI || _renderUI->IsPreMultipliedAlpha() != premultiplied)
                _renderUI = std::make_unique<RUI_Dx12>("RenderUI", _device, premultiplied);

            if (_renderUI->IsInit())
            {
                const bool fullUI = DisplayRegion().Matches(ui->width, ui->height);
                const auto region = ColorRegion(fIndex);
                if (fullUI || region.Matches(ui->width, ui->height))
                {
                    UINT recordingSlot;
                    auto commandList = scCommands.Get(&recordingSlot);
                    if (commandList == nullptr)
                        return false;
                    if (!_renderUI->Dispatch((IDXGISwapChain3*) _swapChain, commandList, ui->GetResource(), ui->state,
                                             recordingSlot, { ui->left, ui->top, ui->width, ui->height,
                                                              fullUI ? 0u : region.left, fullUI ? 0u : region.top },
                                             scCommands.Resources()))
                    {
                        scCommands.CancelEmpty();
                        return false;
                    }
                    _noUi[fIndex] = false;
                }
            }
        }
        else if (!ui)
        {
            LOG_WARN("UI resource is nullptr");
        }
    }

    if (IsActive() && !IsPaused())
    {
        if (State::Instance().fgHudlessCompare)
        {
            const auto hudlessEntry = _frameResources[fIndex].find(FG_ResourceType::HudlessColor);
            auto* hudless = hudlessEntry == _frameResources[fIndex].end() ? nullptr : &hudlessEntry->second;
            if (hudless && (hudless->validity == FG_ResourceValidity::UntilPresent ||
                            hudless->validity == FG_ResourceValidity::UntilPresentFromDispatch))
            {
                LOG_DEBUG("Hudless[{}] resource: {:X}, copy: {}", fIndex, (size_t) hudless->resource,
                          (size_t) hudless->copy);
                if (_hudlessCompare.get() == nullptr)
                {
                    _hudlessCompare = std::make_unique<HC_Dx12>("HudlessCompare", _device);
                }
                else
                {
                    if (_hudlessCompare->IsInit())
                    {
                        UINT recordingSlot;
                        auto commandList = scCommands.Get(&recordingSlot);
                        if (commandList == nullptr)
                            return false;
                        _hudlessCompare->Dispatch((IDXGISwapChain3*) _swapChain, commandList, hudless->GetResource(),
                                                  hudless->state, recordingSlot, scCommands.Resources());
                    }
                }
            }
            else if (!hudless)
            {
                LOG_WARN("Hudless resource is nullptr");
            }
        }
    }

    if (!scCommands.Submit())
        return false;

    _fgFramePresentId++;

    return Dispatch(key, resourceLock);
}

bool XeFG_Dx12::OpenAdmissionSlot(int index)
{
    if (_swapchainDestroyUncertain || index < 0 || index >= BUFFER_COUNT || !_frameCount ||
        !_swapChainContext || _admissionFailed) return false;
    auto& slot = _admissionSlots[index];
    const auto distance = (GetIndex() - index + BUFFER_COUNT) % BUFFER_COUNT;
    if (_frameCount < static_cast<UINT64>(distance)) return false;
    const auto serial = _frameCount - distance;
    if (slot.key.epoch == _admissionEpoch && slot.key.sourceSerial == serial) return true;
    // Ring arithmetic never establishes a late source's identity.
    if (index != GetIndex() || serial <= _suppressedThrough) return false;
    if (_admissionSuppressed && _probeCompleteSerial && serial > _probeCompleteSerial && !RearmAdmission()) return false;
    slot = {};
    slot.key = { _admissionEpoch, serial, static_cast<unsigned>(index), LatencyFrameId(serial) };
    slot.reversed = _initializedReversedDepth;
    slot.infinite = _infiniteDepth;
    return true;
}

std::optional<xefg::FrameKey> XeFG_Dx12::BindSourceFrame(std::uint64_t serial, std::uint32_t sdkId)
{
    if (serial != _frameCount || !OpenAdmissionSlot(GetIndex())) return std::nullopt;
    auto& slot = _admissionSlots[GetIndex()];
    if (slot.tagged || slot.attempted || slot.poisoned) return std::nullopt;
    slot.key.sdkId = sdkId; // Explicit modern binding permits the game's ID zero.
    slot.explicitSdkId = true;
    return slot.key;
}

bool XeFG_Dx12::SetSourceInfiniteDepth(const xefg::FrameKey& key,bool infinite)
{
    if(key.ringIndex>=BUFFER_COUNT)return false;
    std::unique_lock<std::shared_mutex> lock(_resourceMutex[key.ringIndex]);
    auto& slot=_admissionSlots[key.ringIndex];
    if(key.epoch!=_admissionEpoch || !key.sourceSerial || key.sourceSerial>_frameCount ||
       _frameCount-key.sourceSerial>=BUFFER_COUNT || slot.key!=key || slot.attempted || slot.poisoned)return false;
    slot.infinite=infinite;
    return true;
}

bool XeFG_Dx12::SetResourceForFrame(const xefg::FrameKey& key, Dx12Resource* resource)
{
    if (!resource || key.ringIndex >= BUFFER_COUNT || key.epoch != _admissionEpoch ||
        _admissionSlots[key.ringIndex].key != key || key.sourceSerial > _frameCount ||
        _frameCount - key.sourceSerial >= BUFFER_COUNT ||
        (resource->frameIndex >= 0 && unsigned(resource->frameIndex) != key.ringIndex))
    { _admissionRejected = true; return false; }
    auto input = *resource;
    input.frameIndex = key.ringIndex;
    return SetResource(&input);
}

std::optional<xefg::FrameKey> XeFG_Dx12::AcceptedSourceFrame() const
{
    if (!_presentPrepared || _preparedFrame.epoch != _admissionEpoch) return std::nullopt;
    return _preparedFrame;
}

bool XeFG_Dx12::SuppressAdmission()
{
    _presentPrepared = false;
    _lastPresentedFrames.store(0, std::memory_order_release);
    if (_admissionFailed) return false;
    // ForceXeLL uses a confirmed enabled context for markers alone. Its
    // intentional absence of generation guides does not require an Off/On cycle.
    if (_sdkGeneration == SdkGeneration::LatencyOnly && State::Instance().activeFgInput == FGInput::ForceXeLL)
        return true;
    if (_admissionSuppressed && _sdkGeneration == SdkGeneration::Off) return true;
    bool deferred = false;
    if (const auto result = SetSdkEnabled(false, &deferred); result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        if (deferred) return false;
        _admissionFailed = true;
        _interpolationFailed = true;
        State::Instance().fgChanged = true;
        NoteAdmissionFailure(result, "suppress (frame without guides)");
        return false;
    }
    _admissionSuppressed = true;
    _admissionRejected = false;
    _probeCompleteSerial = 0;
    _suppressedThrough = _frameCount;
    for (unsigned index = 0; index < BUFFER_COUNT; ++index)
    {
        auto& slot = _admissionSlots[index];
        _suppressedThrough = std::max(_suppressedThrough, slot.key.sourceSerial);
        slot = {};
        _resourceReady[index].clear();
        _noUi[index] = _noHudless[index] = true;
    }
    return true;
}

bool XeFG_Dx12::RearmAdmission()
{
    if (_admissionFailed) return false;
    if (!_admissionSuppressed) return true;
    if (!_probeCompleteSerial || _frameCount <= _probeCompleteSerial || _frameCount <= _suppressedThrough) return false;
    bool deferred = false;
    if (const auto result = SetSdkEnabled(!_generationOff, &deferred); result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        if (deferred) return false;
        _admissionFailed = true;
        _interpolationFailed = true;
        State::Instance().fgChanged = true;
        NoteAdmissionFailure(result, "rearm (guides back)");
        return false;
    }
    _admissionSuppressed = false;
    _admissionRejected = false;
    _probeCompleteSerial = 0;
    return true;
}

void XeFG_Dx12::NoteAdmissionFailure(int result, const char* where)
{
    namespace R = xefg::AdmissionRecovery;
    auto& r = _admissionRecovery;
    r.Follow(_sdkContextGeneration.load());
    r.Failed(result, _frameCount);
    Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::XefgAdmissionFailed);
    if (r.Retryable())
        LOG_WARN("XeMFG kare üretimi durdu: SetEnabled başarısız ({}) [{}], kare {}. Yeniden deneme {} kare sonra "
                 "(deneme {}/{}).", result, where, _frameCount, R::Backoff(r.attempts), r.attempts + 1, R::MaxAttempts);
    else
        LOG_ERROR("XeMFG kare üretimi durdu: SetEnabled başarısız ({}) [{}], kare {}. Bu hata kendiliğinden düzelmez; "
                  "swapchain yeniden oluşturulunca (Alt+Enter, çözünürlük değişimi) yeniden denenir.", result, where,
                  _frameCount);
}

bool XeFG_Dx12::TryRecoverAdmission()
{
    auto& r = _admissionRecovery;
    r.Follow(_sdkContextGeneration.load());
    // A failed count change sets only _interpolationFailed: the SDK contract requires a new swapchain.
    if (_interpolationFailed && !_admissionFailed)
        r.BlockCountChange();
    if (!_admissionFailed || _swapChainContext == nullptr || _swapchainDestroyUncertain ||
        _destroyCallInProgress.load() || State::Instance().isShuttingDown || !r.Due(_frameCount))
        return false;
    // Only an acknowledged Off re-establishes safe real-only forwarding. Never
    // re-enable from the uncertain state the failure left behind.
    bool deferred = false;
    const auto result = SetSdkEnabled(false, &deferred);
    if (deferred)
        return false;
    r.Attempted();
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        NoteAdmissionFailure(result, "recovery Off");
        return false;
    }
    _admissionFailed = false;
    _interpolationFailed = false;
    _admissionSuppressed = false;
    _admissionRejected = false;
    _presentPrepared = false;
    _probeCompleteSerial = 0;
    _suppressedThrough = std::max(_suppressedThrough, _frameCount);
    for (unsigned index = 0; index < BUFFER_COUNT; ++index)
    {
        auto& slot = _admissionSlots[index];
        _suppressedThrough = std::max(_suppressedThrough, slot.key.sourceSerial);
        slot = {};
        _resourceReady[index].clear();
        _noUi[index] = _noHudless[index] = true;
    }
    _lastPresentedFrames.store(0, std::memory_order_release);
    // The SDK is Off. The ordinary FG-change path pauses for a few frames and activates again.
    _isActive = false;
    _waitingNewFrameData = false;
    State::Instance().fgChanged = true;
    UpdateTarget();
    Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::XefgAdmissionRecovered);
    LOG_INFO("XeMFG kurtarıldı: SetEnabled(false) onaylandı (deneme {}), kare üretimi yeniden başlatılıyor.", r.attempts);
    return true;
}

void XeFG_Dx12::BeginPresentAdmission()
{
    _presentPrepared = false;
    _lastPresentedFrames.store(0, std::memory_order_release);
}

void XeFG_Dx12::SkipPresentAdmission()
{
    _presentPrepared = false;
    SuppressAdmission();
}

xefg::ColorRect XeFG_Dx12::DisplayRegion() const
{
    const auto& state = State::Instance();
    const auto& desc = state.currentSwapchainDesc.BufferDesc;
    // The wrapper refreshes this descriptor after ResizeBuffers and ResizeBuffers1.
    if (_swapChain && state.currentFGSwapchain == _swapChain && desc.Width && desc.Height)
        return {0, 0, desc.Width, desc.Height};
    return {0, 0, _width, _height};
}

// resourceBase is local to each texture. Intel requires equal color-region sizes.
xefg::ColorRect XeFG_Dx12::ColorRegion(unsigned index) const
{
    const auto display = DisplayRegion();
    if (State::Instance().activeFgInput == FGInput::Upscaler)
        return display; // This route uses the SDK's implicit full back buffer.

    auto* config = Config::Instance();
    const bool useDisplaySize = !_interpolationWidth[index] && !_interpolationHeight[index];
    const std::uint64_t sourceWidth = useDisplaySize ? display.width : _interpolationWidth[index];
    const unsigned sourceHeight = useDisplaySize ? display.height : _interpolationHeight[index];
    const auto width = config->FGRectWidth.has_value() ? static_cast<std::uint64_t>(*config->FGRectWidth) : sourceWidth;
    const auto height = config->FGRectHeight.has_value() ? static_cast<unsigned>(*config->FGRectHeight) : sourceHeight;
    if (!width || !height || width > display.width || height > display.height) return {};

    const unsigned roomX = display.width - static_cast<unsigned>(width);
    const unsigned roomY = display.height - height;
    const unsigned left = config->FGRectLeft.value_or(_interpolationLeft[index].value_or(roomX / 2));
    const unsigned top = config->FGRectTop.value_or(_interpolationTop[index].value_or(roomY / 2));
    if (left > roomX || top > roomY) return {};
    return {left, top, static_cast<unsigned>(width), height};
}

bool XeFG_Dx12::TagStoredResource(FG_ResourceType type, const xefg::FrameKey& key)
{
    const auto index = key.ringIndex;
    if (index >= BUFFER_COUNT || _admissionSuppressed || _admissionFailed) return false;
    auto& slot = _admissionSlots[index];
    if (slot.key != key || slot.poisoned || !_frameResources[index].contains(type)) return false;
    auto& resource = _frameResources[index].at(type);
    const unsigned bit = type == FG_ResourceType::Depth ? xefg::Depth : type == FG_ResourceType::Velocity ? xefg::Motion :
        type == FG_ResourceType::HudlessColor ? xefg::Hudless : xefg::UI;
    if (!(slot.staged & bit)) return false;
    bool localOnly = false;
    if (type == FG_ResourceType::UIColor)
    {
        // Optional UI can still be drawn locally. Intel interprets alpha using its
        // immutable initialization flag, even when the user changes the live setting.
        const bool sdkPremultiplied = !(_slInputFlags & XEFG_SWAPCHAIN_INIT_FLAG_UITEXTURE_NOT_PREMUL_ALPHA);
        if (XeFGProxy::SetUiCompositionState() == nullptr || !_slInputFlagsKnown ||
            sdkPremultiplied != slot.uiPremultiplied)
            localOnly = true;
        if (Config::Instance()->FGDrawUIOverFG.value_or_default() && DisplayRegion().Matches(resource.width, resource.height) && !ColorRegion(index).Matches(resource.width, resource.height))
            localOnly = true; // Full-display manual overlay on a letterboxed frame.
    }
    auto data = GetResourceData(type, index);
    if (!data.pResource || !data.resourceSize.x || !data.resourceSize.y) return false;
    if (type == FG_ResourceType::HudlessColor || type == FG_ResourceType::UIColor)
    {
        if (!localOnly && !ColorRegion(index).Matches(data.resourceSize.x, data.resourceSize.y))
        { if (slot.tagged & bit) slot.poisoned = true; return false; }
    }
    const auto version = Version();
    const bool onlyNow = data.validity == XEFG_SWAPCHAIN_RV_ONLY_NOW;
    const bool recordsResource = onlyNow || (version < feature_version { 1, 2, 2 } && resource.cmdList &&
        resource.state == D3D12_RESOURCE_STATE_COPY_SOURCE);
    if (recordsResource)
    {
        const auto list = reinterpret_cast<std::uintptr_t>(resource.cmdList);
        const auto generation = FrameLifecycle::Dx12::Uses().Generation(list);
        if (!generation || !FrameLifecycle::Dx12::Uses().KeepBatch(list, generation, { data.pResource }))
            return false;
        resource.copyProducer103 = FrameLifecycle::Dx12::Uses().CaptureRecording(list, generation);
    }
    xefg::InputUses103::Token consumer;
    if (!onlyNow)
    {
        consumer = _inputUses103.Reserve({ reinterpret_cast<std::uintptr_t>(_swapChainContext),
            _presentOwnerIdentity, _sdkContextGeneration, key }, data.pResource, _applicationCommandQueue103);
        if (!consumer) return false;
    }
    if (localOnly)
    {
        // A local UI draw has the same pending frame lifetime. Its actual SC
        // recording supplies its own queue fence; the frame lease prevents a
        // future copy overwrite before this source's native Present.
        if (consumer) _inputUses103.Accepted(consumer);
        if (resource.copy) GpuCopyRetirement103::ObserveUses(resource.GetResource());
        return true;
    }
    bool attempted = false;
    const bool ok = xefg::TagResourceWithState(version < feature_version { 1, 2, 2 }, resource.cmdList != nullptr,
        resource.state == D3D12_RESOURCE_STATE_COPY_SOURCE,
        [&](bool forward) {
            ResourceBarrier(resource.cmdList, resource.GetResource(),
                forward ? D3D12_RESOURCE_STATE_COPY_SOURCE : D3D12_RESOURCE_STATE_COPY_DEST,
                forward ? D3D12_RESOURCE_STATE_COPY_DEST : D3D12_RESOURCE_STATE_COPY_SOURCE);
        },
        [&](bool transitioned) {
            if (transitioned) data.incomingState = D3D12_RESOURCE_STATE_COPY_DEST;
            if (consumer && !_inputUses103.Expose(consumer)) return false;
            attempted = true;
            // An attempted SDK tag cannot be undone with an undocumented null texture.
            NoteSdkIdAttempt(key.sdkId);
            const auto result = XeFGProxy::D3D12TagFrameResource()(_swapChainContext, resource.cmdList, key.sdkId, &data);
            // Positive XeFG warnings still accept this input. Only an error can
            // reject its frame ID; accepted resources keep their normal consumer lease.
            if (result < XEFG_SWAPCHAIN_RESULT_SUCCESS) slot.poisoned = true;
            else if (consumer) _inputUses103.Accepted(consumer);
            return result >= XEFG_SWAPCHAIN_RESULT_SUCCESS;
        });
    if (!ok)
    {
        if (consumer && !attempted) _inputUses103.CancelUnexposed(consumer);
        return false;
    }
    slot.tagged |= bit;
    SetResourceReady(type, index);
    if (type == FG_ResourceType::UIColor) _noUi[index] = false;
    if (type == FG_ResourceType::HudlessColor) _noHudless[index] = false;
    if (resource.copy) GpuCopyRetirement103::ObserveUses(resource.GetResource());
    return true;
}

bool XeFG_Dx12::InputProducersReady103(const xefg::FrameKey& key)
{
    if (key.ringIndex >= BUFFER_COUNT || key.epoch != _admissionEpoch ||
        _admissionSlots[key.ringIndex].key != key) return false;
    for (const auto& [type, resource] : _frameResources[key.ringIndex])
    {
        const unsigned bit = type == FG_ResourceType::Depth ? xefg::Depth :
            type == FG_ResourceType::Velocity ? xefg::Motion :
            type == FG_ResourceType::HudlessColor ? xefg::Hudless :
            type == FG_ResourceType::UIColor ? xefg::UI : xefg::None;
        if (!(_admissionSlots[key.ringIndex].staged & bit)) continue;
        if ((resource.copy || resource.copyProducer103 || resource.validity == FG_ResourceValidity::ValidNow) &&
            !FrameLifecycle::Dx12::ProducerReadyForQueue103(resource.copyProducer103, _applicationCommandQueue103))
            return false;
    }
    return true;
}

bool XeFG_Dx12::SetResource(Dx12Resource* inputResource)
{
    const bool result = SetResourceInternal(inputResource);
    // False also represents an explicit first-only policy ignore. Only the
    // exact-source admission path can decide whether an SDK ID was poisoned.
    if (!result) _admissionRejected = true;
    return result;
}

bool XeFG_Dx12::SetResourceInternal(Dx12Resource* inputResource)
{
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return _tagRejects.Note(xefg::TagReject::TimelineOwner); }
    if (inputResource == nullptr) return _tagRejects.Note(xefg::TagReject::NullInput);

    // Work on a local descriptor: never relabel a caller's transient resource lifetime.
    Dx12Resource input = *inputResource;
    inputResource = &input;
    auto fIndex = inputResource->frameIndex;
    if (fIndex < 0) fIndex = GetIndex();
    if (fIndex < 0 || fIndex >= BUFFER_COUNT) return _tagRejects.Note(xefg::TagReject::BadIndex);
    auto& type = inputResource->type;
    const unsigned bit = type == FG_ResourceType::Depth ? xefg::Depth :
        type == FG_ResourceType::Velocity ? xefg::Motion :
        type == FG_ResourceType::HudlessColor ? xefg::Hudless :
        type == FG_ResourceType::UIColor ? xefg::UI : xefg::None;
    if (!bit) return _tagRejects.Note(xefg::TagReject::BadType);
    const bool declaredTransient = input.validity == FG_ResourceValidity::ValidNow ||
                                   input.validity == FG_ResourceValidity::ValidButMakeCopy;
    const xefg::ResourceIdentity declaration {
        reinterpret_cast<std::uintptr_t>(input.resource),
        declaredTransient ? reinterpret_cast<std::uintptr_t>(input.cmdList) : 0,
        input.width, input.height, input.left, input.top, static_cast<unsigned>(input.state),
        input.validity == FG_ResourceValidity::ValidNow ? 0u :
            input.validity == FG_ResourceValidity::ValidButMakeCopy ? 1u : 2u };
    std::unique_lock<std::shared_mutex> lock(_resourceMutex[fIndex]);
    auto& slot = _admissionSlots[fIndex];
    const auto distance = (GetIndex() - fIndex + BUFFER_COUNT) % BUFFER_COUNT;
    const bool existingSource = slot.key.epoch == _admissionEpoch && slot.key.sourceSerial &&
        _frameCount >= static_cast<UINT64>(distance) && slot.key.sourceSerial == _frameCount - distance;
    if (existingSource)
    {
        // Policy ignore is not an accepted replacement, including after tagging.
        // Preserve the existing FromDispatch exception to the first-HUDless rule.
        if (type == FG_ResourceType::HudlessColor && (slot.staged & xefg::Hudless) &&
            Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default() &&
            input.validity != FG_ResourceValidity::UntilPresentFromDispatch) return _tagRejects.Note(xefg::TagReject::FirstHudlessPolicy);
        if (slot.tagged & bit)
        {
            const auto& taggedDeclaration = slot.declarations[xefg::ResourceIndex(bit)];
            const bool optional = type == FG_ResourceType::HudlessColor || type == FG_ResourceType::UIColor;
            // Mandatory duplicates keep their existing pointer/rectangle
            // rejection boundary. Only optional tags admit idempotent repeats.
            const bool incompatible = optional ? taggedDeclaration != declaration :
                taggedDeclaration.resource != declaration.resource || taggedDeclaration.width != declaration.width ||
                taggedDeclaration.height != declaration.height || taggedDeclaration.left != declaration.left ||
                taggedDeclaration.top != declaration.top;
            if (incompatible)
            {
                slot.poisoned = true;
                return _tagRejects.Note(xefg::TagReject::IncompatibleDuplicate);
            }
            // Identical declaration is already admitted. Never mutate or recopy
            // the descriptor/copy whose identity the SDK has accepted.
            const bool repeatAccepted = (type == FG_ResourceType::HudlessColor || type == FG_ResourceType::UIColor) &&
                !slot.poisoned && !slot.attempted && !_admissionFailed && !_admissionSuppressed &&
                slot.key.sourceSerial > _suppressedThrough && !input.waitingExecution && IsActive() && !IsPaused();
            return repeatAccepted || _tagRejects.Note(xefg::TagReject::IdempotentRepeat);
        }
    }
    if (!input.resource) return _tagRejects.Note(xefg::TagReject::NullResource);
    if (type != FG_ResourceType::UIColor && (!IsActive() || IsPaused())) return _tagRejects.Note(xefg::TagReject::InactiveOrPaused);
    const auto desc = inputResource->resource->GetDesc();
    const bool extent = inputResource->width && inputResource->height &&
        inputResource->width <= UINT32_MAX && inputResource->left <= desc.Width &&
        inputResource->width <= desc.Width - inputResource->left && inputResource->top <= desc.Height &&
        inputResource->height <= desc.Height - inputResource->top;
    const bool transient = inputResource->validity == FG_ResourceValidity::ValidNow ||
                           inputResource->validity == FG_ResourceValidity::ValidButMakeCopy;
    // Same short-circuit order as before: OpenAdmissionSlot runs only when the first two checks pass.
    if (!xefg::ValidResourceInput(fIndex, BUFFER_COUNT, true, extent, transient, inputResource->cmdList != nullptr))
        return _tagRejects.Note(xefg::TagReject::InvalidInput);
    if (inputResource->waitingExecution) return _tagRejects.Note(xefg::TagReject::WaitingExecution);
    if (!OpenAdmissionSlot(fIndex)) return _tagRejects.Note(xefg::TagReject::SlotClosed);
    if (slot.poisoned) return _tagRejects.Note(xefg::TagReject::SlotPoisoned);
    if (slot.attempted) return _tagRejects.Note(xefg::TagReject::SlotAttempted);
    if (slot.key.sourceSerial <= _suppressedThrough) return _tagRejects.Note(xefg::TagReject::SuppressedSerial);
    if (!slot.key.sdkId && !slot.explicitSdkId) return _tagRejects.Note(xefg::TagReject::NoSdkId);
    // A suppressed source is a metadata-only recovery probe. No transient
    // pointer survives, no copy/tag/readiness or consumer handoff is fabricated.
    if (_admissionSuppressed)
    {
        if (type == FG_ResourceType::Depth) { slot.staged |= xefg::Depth; slot.depth = { input.width, input.height }; }
        if (type == FG_ResourceType::Velocity) { slot.staged |= xefg::Motion; slot.motion = { input.width, input.height }; }
        if ((slot.staged & (xefg::Depth | xefg::Motion)) == (xefg::Depth | xefg::Motion) && slot.depth == slot.motion)
            _probeCompleteSerial = slot.key.sourceSerial;
        return _tagRejects.Note(xefg::TagReject::SuppressedProbe);
    }

    if (type == FG_ResourceType::HudlessColor || type == FG_ResourceType::UIColor)
    {
        const bool manualFullUI = type == FG_ResourceType::UIColor && Config::Instance()->FGDrawUIOverFG.value_or_default() &&
                                  DisplayRegion().Matches(input.width, input.height);
        if (!manualFullUI && !ColorRegion(fIndex).Matches(input.width, input.height)) return _tagRejects.Note(xefg::TagReject::RegionMismatch);
    }

    if (type == FG_ResourceType::HudlessColor)
    {
        if (Config::Instance()->FGDisableHudless.value_or_default())
            return _tagRejects.Note(xefg::TagReject::HudlessDisabled);

        // Making a copy if it's just valid now to be able to use it later
        if (State::Instance().fgHudlessCompare && inputResource->validity == FG_ResourceValidity::ValidNow)
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;

        if ((slot.staged & xefg::Hudless) && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return _tagRejects.Note(xefg::TagReject::HudlessAlreadyStaged);
        }

        if ((slot.staged & xefg::Hudless) && Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default() &&
            inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
        {
            return _tagRejects.Note(xefg::TagReject::FirstHudlessPolicy);
        }
    }

    if (type == FG_ResourceType::UIColor)
    {
        if (Config::Instance()->FGDisableUI.value_or_default())
            return _tagRejects.Note(xefg::TagReject::UiDisabled);

        // Making a copy if it's just valid now
        if (Config::Instance()->FGDrawUIOverFG.value_or_default() &&
            inputResource->validity == FG_ResourceValidity::ValidNow)
        {
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;
        }

        if ((slot.staged & xefg::UI) && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return _tagRejects.Note(xefg::TagReject::UiAlreadyStaged);
        }
    }

    if (type == FG_ResourceType::Distortion)
    {
        if (!_noDistortionField[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return _tagRejects.Note(xefg::TagReject::DistortionStaged);
        }
    }

    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) && _frameResources[fIndex].contains(type))
    {
        return _tagRejects.Note(xefg::TagReject::AlreadyStaged);
    }

    if (inputResource->cmdList == nullptr && inputResource->validity == FG_ResourceValidity::ValidNow)
    {
        LOG_ERROR("{}, validity == ValidNow but cmdList is nullptr!", magic_enum::enum_name(type));
        return _tagRejects.Note(xefg::TagReject::NoCommandList);
    }

    if (type == FG_ResourceType::Distortion)
    {
        LOG_TRACE("Distortion field is not supported by XeFG");
        return _tagRejects.Note(xefg::TagReject::DistortionUnsupported);
    }

    // Prepare a separate descriptor. A previous staged copy is not the image
    // of a newly accepted source merely because it occupied the same map entry.
    Dx12Resource candidate {};
    auto fResource = &candidate;
    fResource->type = type;
    fResource->state = inputResource->state;
    fResource->validity = inputResource->validity;
    fResource->resource = inputResource->resource;
    fResource->top = inputResource->top;
    fResource->left = inputResource->left;
    fResource->width = inputResource->width;
    fResource->height = inputResource->height;
    fResource->cmdList = inputResource->cmdList;
    fResource->frameIndex = fIndex;
    fResource->receipt = inputResource->receipt;
    fResource->copyProducer103 = inputResource->copyProducer103;
    fResource->nativeGameHudless=inputResource->nativeGameHudless && type==FG_ResourceType::HudlessColor && fIndex==GetIndex() &&
        inputResource->nativeHudlessFrame==_frameCount && inputResource->nativeHudlessSource && inputResource->nativeHudlessGeneration;
    fResource->nativeHudlessFrame=fResource->nativeGameHudless?inputResource->nativeHudlessFrame:0;
    fResource->nativeHudlessSource=fResource->nativeGameHudless?inputResource->nativeHudlessSource:0;
    fResource->nativeHudlessGeneration=fResource->nativeGameHudless?inputResource->nativeHudlessGeneration:0;

    auto willFlip = State::Instance().activeFgInput == FGInput::Upscaler &&
                    Config::Instance()->FGResourceFlip.value_or_default() &&
                    (type == FG_ResourceType::Velocity || type == FG_ResourceType::Depth);

    // Resource flipping
    if (willFlip)
    {
        if (fIndex != GetIndex() || !FlipResource(fResource)) return _tagRejects.Note(xefg::TagReject::FlipFailed);
    }

    // Depth Invert
    // https://github.com/intel/xess/issues/50
    static auto version = Version();

    // SDK version 2.1.1 fixed this
    if (version < feature_version { 1, 2, 2 } && _device != nullptr && type == FG_ResourceType::Depth &&
        !Config::Instance()->FGXeFGDepthInverted.value_or_default())
    {
        if (_depthInvert.get() == nullptr)
        {
            _depthInvert = std::make_unique<DI_Dx12>("DepthInvert", _device);
        }
        else if (_depthInvert->IsInit())
        {
            if (_depthInvert->CreateBufferResource(_device, fResource->GetResource(), fResource->width,
                                                   fResource->height, fResource->state) &&
                _depthInvert->Buffer() != nullptr)
            {
                auto cmdList = (fResource->cmdList != nullptr) ? fResource->cmdList : GetUICommandList(fIndex);
                if (cmdList == nullptr)
                {
                    LOG_ERROR("XeFG depth conversion skipped: UI command list unavailable");
                    return _tagRejects.Note(xefg::TagReject::NoUiCommandList);
                }

                const auto listIdentity = reinterpret_cast<std::uintptr_t>(cmdList);
                const auto generation = FrameLifecycle::Dx12::Uses().Generation(listIdentity);
                if (!FrameLifecycle::Dx12::Uses().KeepBatch(
                        listIdentity, generation, { fResource->GetResource(), _depthInvert->Buffer() }, {},
                        { _depthInvert->Buffer() }))
                    return _tagRejects.Note(xefg::TagReject::DepthInvertBatch);
                if (!_depthInvert->SetBufferState(cmdList, D3D12_RESOURCE_STATE_UNORDERED_ACCESS))
                    return _tagRejects.Note(xefg::TagReject::DepthInvertState);
                const bool inverted =
                    _depthInvert->Dispatch(cmdList, fResource->GetResource(), _depthInvert->Buffer());
                const bool restored = _depthInvert->SetBufferState(cmdList, fResource->state);
                if (!inverted || !restored)
                    return _tagRejects.Note(xefg::TagReject::DepthInvertDispatch);
                fResource->copy = _depthInvert->Buffer();
                fResource->cmdList = cmdList;
                fResource->RecordCopyReceipt(cmdList, generation);
            }
        }
    }

    // We usually don't copy any resources for XeFG, the ones with this tag are the exception
    if (inputResource->cmdList != nullptr && fResource->validity == FG_ResourceValidity::ValidButMakeCopy)
    {
        LOG_DEBUG("Making a resource copy of: {}", magic_enum::enum_name(type));

        ID3D12Resource* copyOutput = nullptr;

        if (_resourceCopy[fIndex].contains(type))
            copyOutput = _resourceCopy[fIndex][type];

        const bool copied = CopyResource(inputResource->cmdList, inputResource->resource, &copyOutput, inputResource->state);
        // CreateBufferResource can retire/clear the old allocation on failure.
        // Preserve its returned ownership value and discard any untagged stale staging.
        _resourceCopy[fIndex][type] = copyOutput;
        if (!copied)
        {
            _frameResources[fIndex].erase(type);
            _resourceReady[fIndex].erase(type);
            slot.staged &= ~bit;
            if (type == FG_ResourceType::UIColor) _noUi[fIndex] = true;
            if (type == FG_ResourceType::HudlessColor) _noHudless[fIndex] = true;
            LOG_ERROR("{}, CopyResource error!", magic_enum::enum_name(type));
            return _tagRejects.Note(xefg::TagReject::CopyFailed);
        }

        _resourceCopy[fIndex][type]->SetName(std::format(L"_resourceCopy[{}][{}]", fIndex, (UINT) type).c_str());
        fResource->copy = copyOutput;
        fResource->state = D3D12_RESOURCE_STATE_COPY_DEST;
        fResource->RecordCopyReceipt(fResource->cmdList, FrameLifecycle::Dx12::Uses().Generation(
            reinterpret_cast<std::uintptr_t>(fResource->cmdList)));

        fResource->validity = FG_ResourceValidity::UntilPresent;
    }

    if (type == FG_ResourceType::Velocity || type == FG_ResourceType::Depth)
    {
        auto& lastFormat = type == FG_ResourceType::Velocity ? _motionFormat : _depthFormat;
        const auto previous = lastFormat.exchange(desc.Format, std::memory_order_relaxed);
        if (previous != DXGI_FORMAT_UNKNOWN && previous != desc.Format)
            _guideFormatChanges.fetch_add(1, std::memory_order_relaxed);
    }
    _frameResources[fIndex][type] = candidate;
    fResource = &_frameResources[fIndex][type];
    slot.declarations[xefg::ResourceIndex(bit)] = declaration;
    if (type == FG_ResourceType::UIColor)
        slot.uiPremultiplied = Config::Instance()->FGUIPremultipliedAlpha.value_or_default();
    slot.staged |= bit;
    if (type == FG_ResourceType::Depth) slot.depth = { fResource->width, fResource->height };
    if (type == FG_ResourceType::Velocity) slot.motion = { fResource->width, fResource->height };
    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) ||
        fResource->validity != FG_ResourceValidity::UntilPresent)
    {
        if (!TagStoredResource(type, slot.key)) return _tagRejects.Note(xefg::TagReject::TagFailed);
    }

    LOG_TRACE("_frameResources[{}][{}]: {:X}", fIndex, magic_enum::enum_name(type), (size_t) fResource->GetResource());

    return true;
}

ID3D12CommandQueue* XeFG_Dx12::GuideReadQueue(IDXGISwapChain* chain)
{
    if (!chain || chain != _swapChain || !CanRestoreRetainedSwapchain())
        return nullptr;
    // Flip and the old SDK depth correction can submit an additional UI list.
    // On the common queue that list and the SDK tag share the producer's order.
    if (_gameCommandQueue != _applicationCommandQueue103)
    {
        static const auto version = Version();
        if (Config::Instance()->FGResourceFlip.value_or_default() ||
            (version < feature_version { 1, 2, 2 } && !Config::Instance()->FGXeFGDepthInverted.value_or_default()))
            return nullptr;
    }
    return _applicationCommandQueue103;
}

void XeFG_Dx12::SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) { _gameCommandQueue = queue; }

bool XeFG_Dx12::ReleaseSwapchain(HWND hwnd)
{
    if (hwnd != _hwnd || _hwnd == NULL)
        return false;

    // A synchronous callback into an unfinished shutdown cannot certify that
    // the old swap chain has been released.
    if (_shutdownInProgress.load(std::memory_order_acquire))
        return false;

    std::optional<OwnedLockGuard> lock;
    if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
    {
        if (Mutex.isOwnedByCurrentThread())
            return false;
        // Another thread using label 1 is still another owner. Wait for its
        // actual lease, then do the work; never return unperformed success.
        lock.emplace(Mutex, 1);
    }

    return Shutdown();
}

bool XeFG_Dx12::CanRestoreRetainedSwapchain() const
{
    return !_swapchainDestroyUncertain && !_shutdownInProgress.load(std::memory_order_acquire) &&
           !State::Instance().isShuttingDown && _swapChainContext && _swapChainContextReady && _presentOwnerIdentity;
}

bool XeFG_Dx12::RebindRetainedSwapchain(IDXGISwapChain* swapchain, void* context, std::uint64_t sdkGeneration,
                                        std::uintptr_t queueOwnerIdentity)
{
    if (!CanRestoreRetainedSwapchain() || _swapChainContext != context || _sdkContextGeneration != sdkGeneration)
        return false;

    const auto source = QualifyPresentSource(swapchain);
    if (!source || source.owner != queueOwnerIdentity) return false;

    // Borrow the exact interface the host now owns, without republishing SDK state.
    _swapChain = swapchain;
    return true;
}

void XeFG_Dx12::ResetPresentState()
{
    _streamlineStatusGeneration.fetch_add(1,std::memory_order_release);
    if (++_admissionEpoch == 0) ++_admissionEpoch;
    for (auto& slot : _admissionSlots) slot = {};
    _preparedFrame = {};
    _presentPrepared = _admissionSuppressed = _admissionFailed = false;
    _suppressedThrough = _successfulPresents = _probeCompleteSerial = 0;
    _admissionRejected = false;
    _dynamicSamples.Reset();
    _lastPresentedFrames.store(0, std::memory_order_release);
    const auto key = reinterpret_cast<std::uintptr_t>(_swapChainContext);
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).SetSourceEpoch(key, 0);
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Dx9Host).SetSourceEpoch(key, 0);
}

void XeFG_Dx12::ClearPublishedContext()
{
    _memoryTelemetry.Invalidate();
    _initializedReversedDepth = false;
    _slInputFlagsKnown = false;
    _slInputFlags = 0;
    _presentOwnerIdentity = 0;
    const auto key = reinterpret_cast<std::uintptr_t>(_swapChainContext);
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).ResetContext(key);
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Dx9Host).ResetContext(key);
    _capacityReady = false;
    _publishedCapacity.store(0, std::memory_order_release);
    _requestedInterpolations.store(0, std::memory_order_release);
    _acceptedInterpolations.store(0, std::memory_order_release);
}

void XeFG_Dx12::ResetPublishedState()
{
    ResetPresentState();
    ClearPublishedContext();
}

void XeFG_Dx12::PublishInitializedCapacity()
{
    _uiComposition = false; // Each SDK swap chain starts with UI interpolation.
    _haveHudless.reset();
    _presentOwnerIdentity = PresentOwnerIdentity(_swapChain);
    // An interposer may change the init request. Use the allocation the SDK
    // actually accepted; that immutable maximum bounds every later count call.
    xefg_swapchain_d3d12_init_params_t applied {};
    const auto query = XeFGProxy::D3D12GetInitializationParameters();
    const bool queried = query != nullptr &&
        query(_swapChainContext, &applied) == XEFG_SWAPCHAIN_RESULT_SUCCESS;
    const bool confirmed = queried &&
        applied.maxInterpolatedFrames > 0 && applied.maxInterpolatedFrames <= INT_MAX;
    // Capacity still requires a valid SDK allocation query. Conventions also have
    // a local source: a successful init request. Missing/failed optional queries
    // must not turn its reversed depth into forward depth. An external context
    // without either source keeps unknown flags after ResetPublishedState().
    if (queried)
    {
        _slInputFlagsKnown = true;
        _slInputFlags = static_cast<uint32_t>(applied.initFlags);
    }
    _initializedReversedDepth = _slInputFlagsKnown && (_slInputFlags & XEFG_SWAPCHAIN_INIT_FLAG_INVERTED_DEPTH) != 0;
    const int initialized = confirmed ? static_cast<int>(applied.maxInterpolatedFrames) : 1;
    // A missing dynamic setter does not reduce an allocation confirmed by the
    // SDK. Older providers keep the count selected during initialization until
    // swapchain recreation, for either NR owner.
    _capacity.Initialized(_maxInterpolationCount, initialized, confirmed);
    _maxInterpolationCount = _capacity.Maximum();
    // SDK initialization starts at its accepted maximum. Dispatch must still
    // apply the user's count when a dynamic setter exists. Static providers
    // have already accepted their count and must not retain an old/unknown one.
    _framesToInterpolate = confirmed && XeFGProxy::SetNumInterpolatedFrames() == nullptr ? initialized : -1;
    _acceptedInterpolations.store(confirmed ? initialized : 0, std::memory_order_release);
    _publishedCapacity.store(confirmed ? _maxInterpolationCount : 0, std::memory_order_release);
    _capacityReady = true;
    if (confirmed)
        LOG_INFO("XeFG initialized generated-frame capacity {}, initial API count {}", _maxInterpolationCount, initialized);
    else
        LOG_WARN("XeFG initialization parameters unavailable; limiting count requests to one until context recreation");
}

std::uintptr_t XeFG_Dx12::PresentOwnerIdentity(IUnknown* source)
{
    if (!source) return 0;
    IUnknown* identity = nullptr;
    const auto result = source->QueryInterface(IID_PPV_ARGS(&identity));
    const auto owner = result == S_OK && identity ? reinterpret_cast<std::uintptr_t>(identity) : 0;
    if (identity) identity->Release();
    return owner;
}

XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource(IDXGISwapChain* source) const
{
    const auto owner = PresentOwnerIdentity(source);
    const std::uintptr_t published = _presentOwnerIdentity;
    if (owner && published && owner != published) return { 0, 0, true };
    if (!owner || !published || _swapchainDestroyUncertain) return {};
    return { owner, _admissionEpoch };
}

XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(IDXGISwapChain* source)
{
    return CapturePresentTicket(QualifyPresentSource(source));
}

XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource& source)
{
    return { _dynamicSamples.Capture(reinterpret_cast<std::uintptr_t>(_swapChainContext),
        AcceptedInterpolationCount(), IsActive() && !IsPaused() && !_generationOff && !_admissionSuppressed),
        _preparedFrame, source.owner,
        _presentPrepared && source.owner == _presentOwnerIdentity && source.epoch == _admissionEpoch };
}

std::uint64_t XeFG_Dx12::BeginFinalImageSource(const PresentSource& source,DlssNr::LegacyFrame::SourceStamp stamp)
{
    if(!source || source.owner!=_presentOwnerIdentity || source.epoch!=_admissionEpoch)return 0;
    return _finalImageContinuity.Begin(source.owner,source.epoch,stamp);
}

bool XeFG_Dx12::PrepareFinalImageReset(const xefg::FrameKey& key,xefg::SourceFrame source,const xefg::SceneCutEvidence& cut)
{
    if(key.epoch!=_admissionEpoch || key.sourceSerial!=FrameCount() || source.owner!=_presentOwnerIdentity)
        return source.quality!=xefg::GuideQuality::Ready;
    return _finalImageContinuity.Prepare(key,source,cut);
}

void XeFG_Dx12::AcknowledgeFinalImage(const PresentTicket& ticket,HRESULT originalResult,bool sdkRetainedReset)
{
    // The original result still acknowledges ordinary source continuity. Only
    // the attributable SDK result can also qualify a reset input for recovery.
    const bool prepared=ticket.frame.epoch==_admissionEpoch &&
        xefg::PresentMatches(ticket.frame,_preparedFrame,ticket.sourceOwner,
            _presentOwnerIdentity,ticket.prepared && _presentPrepared,originalResult);
    _finalImageContinuity.Acknowledge(ticket.frame,ticket.sourceOwner,_admissionEpoch,prepared,originalResult,sdkRetainedReset);
}

bool XeFG_Dx12::QualifyPresentReceipt(const PresentTicket& ticket, HRESULT originalResult) const
{
    // Identity is independent of whether the existing SDK query succeeded.
    // A current error remains diagnostic evidence, never a valid queued count.
    return _dynamicSamples.Matches(ticket.sample) && ticket.frame.epoch == _admissionEpoch &&
        xefg::PresentMatches(ticket.frame, _preparedFrame, ticket.sourceOwner,
            _presentOwnerIdentity, ticket.prepared && _presentPrepared, originalResult);
}

bool XeFG_Dx12::PublishPresentStatus(const PresentTicket& ticket, HRESULT originalResult,
    xefg_swapchain_result_t result, const xefg_swapchain_present_status_t& status)
{
    const bool matches = QualifyPresentReceipt(ticket, originalResult);
    ObserveInputPresent103(ticket, matches);
    const bool observed = matches && result == XEFG_SWAPCHAIN_RESULT_SUCCESS &&
        status.frameGenResult == XEFG_SWAPCHAIN_RESULT_SUCCESS;
    _lastPresentedFrames.store(observed ? status.framesPresented : 0, std::memory_order_release);
    const auto accepted = ticket.sample.acceptedInterpolations;
    if (observed && status.isFrameGenEnabled && status.framesPresented > 1 &&
        accepted > 0 && status.framesPresented - 1 <= static_cast<unsigned>(accepted))
        _presentedInterpolations.fetch_add(status.framesPresented - 1, std::memory_order_relaxed);
    if (matches) ++_successfulPresents;
    return observed;
}

void XeFG_Dx12::ObserveInputPresent103(const PresentTicket& ticket, bool matches)
{
    if (!matches) return;
    _inputUses103.Presented({ reinterpret_cast<std::uintptr_t>(_swapChainContext),
        ticket.sourceOwner, _sdkContextGeneration, ticket.frame });
}

unsigned XeFG_Dx12::LastPresentedFrameCount()
{
    // Streamline expects at least the real frame when no observation exists.
    return std::max(1u, _lastPresentedFrames.load(std::memory_order_acquire));
}

void XeFG_Dx12::PublishTelemetryFailure(Lemmylevni::Telemetry::Issue issue)
{
    using namespace Lemmylevni::Telemetry;
    auto& telemetry = For(State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx9wDx12
                              ? Route::Dx9Host : Route::Native);
    if (!telemetry.Enabled()) return;
    // A failed initialization has no usable SDK handle. The owner identifies
    // this diagnostic only; all accepted/capacity/produced values stay unknown.
    const auto key = reinterpret_cast<std::uintptr_t>(this);
    telemetry.SetContext(key);
    telemetry.SetCounts(key, Config::Instance()->FGXeFGInterpolationCount.value_or_default() + 1, 0, 0);
    telemetry.SetHealth(key, issue == Issue::XeLlInitialization ? Health::Failed : Health::Unknown,
                        AntiLagState.load(std::memory_order_relaxed));
    telemetry.SetIssue(key, issue);
}

void XeFG_Dx12::PublishTelemetryPresent(const PresentTicket& admissionTicket, HRESULT originalResult, xefg_swapchain_result_t result,
                                      const xefg_swapchain_present_status_t& status)
{
    const auto& ticket = admissionTicket.sample;
    const bool presentSucceeded = admissionTicket.frame.epoch == _admissionEpoch &&
        xefg::PresentMatches(admissionTicket.frame, _preparedFrame, admissionTicket.sourceOwner,
            _presentOwnerIdentity, admissionTicket.prepared && _presentPrepared, originalResult);
    // Mandatory control input precedes the optional recorder's Enabled gate.
    // No additional SDK/GPU query is made here; failure and successful zero are
    // different observations, and an old epoch cannot enter either consumer.
    const auto now = Util::MillisecondsNow();
    if (!_dynamicSamples.Publish(ticket, now, presentSucceeded, result == XEFG_SWAPCHAIN_RESULT_SUCCESS,
        status.framesPresented, status.isFrameGenEnabled != 0,
        status.frameGenResult == XEFG_SWAPCHAIN_RESULT_SUCCESS)) return;
    using namespace Lemmylevni::Telemetry;
    const auto route = State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx9wDx12
                         ? Route::Dx9Host : Route::Native;
    auto& telemetry = For(route);
    if (!telemetry.Enabled()) return;
    const auto key = ticket.context;
    telemetry.SetContext(key);
    telemetry.SetSourceEpoch(key, ticket.epoch);
    telemetry.SetDisplayTarget(key, GetCurrentProcessId(), reinterpret_cast<std::uintptr_t>(_hwnd));
    const auto requested = RequestedInterpolationCount();
    const auto accepted = AcceptedInterpolationCount();
    telemetry.SetCounts(key, requested > 0 ? requested + 1 : 0, accepted > 0 ? accepted + 1 : 0,
                         HasInitializedCapacity() ? InitializedCapacity() + 1 : 0);
    telemetry.SetHealth(key, _swapChainContextReady ? Health::Ready : Health::Unknown,
                        AntiLagState.load(std::memory_order_relaxed));
    telemetry.Present(key, now, presentSucceeded, result == XEFG_SWAPCHAIN_RESULT_SUCCESS,
        status.framesPresented, status.isFrameGenEnabled != 0,
        status.frameGenResult == XEFG_SWAPCHAIN_RESULT_SUCCESS,
        static_cast<int>(result == XEFG_SWAPCHAIN_RESULT_SUCCESS ? status.frameGenResult : result),
        reinterpret_cast<std::uintptr_t>(static_cast<IFGFeature_Dx12*>(this)));
    // Neither a user setting nor SDK framesPresented proves which motion
    // resource this context consumed. Preserve Unknown until a source-tagged
    // resource observation is associated with this SDK submission.
    if (result == XEFG_SWAPCHAIN_RESULT_ERROR_DEVICE_OUT_OF_MEMORY ||
        (result == XEFG_SWAPCHAIN_RESULT_SUCCESS && status.frameGenResult == XEFG_SWAPCHAIN_RESULT_ERROR_DEVICE_OUT_OF_MEMORY))
        telemetry.SetIssue(key, Issue::ResourcePressure);
}

int XeFG_Dx12::InitializedCapacity()
{
    return std::max(1, _publishedCapacity.load(std::memory_order_acquire));
}
