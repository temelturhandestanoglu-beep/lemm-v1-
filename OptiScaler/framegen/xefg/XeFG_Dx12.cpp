#include "pch.h"
#include "XeFG_Dx12.h"
#include <telemetry/MfgTelemetry.h>
#include <low_latency/LegacyLatency.h>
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
    XeFGProxy::Destroy()(context);

    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("GetProperties error: {} ({})", magic_enum::enum_name(result), (UINT) result);
        return 0;
    }

    LOG_INFO("Max supported interpolations: {}", props.maxSupportedInterpolations);
    return static_cast<int>(props.maxSupportedInterpolations);
}

bool XeFG_Dx12::CreateSwapchainContext(ID3D12Device* device)
{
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

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("D3D12CreateContext error: {} ({})", magic_enum::enum_name(result), (UINT) result);
            PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
            return false;
        }

        _interpolationFailed = false;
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
    ResetPublishedState();

    LOG_DEBUG("");

    if (_swapChainContext != nullptr && !State::Instance().isShuttingDown)
    {
        auto context = _swapChainContext;
        _swapChainContext = nullptr;

        auto result = XeFGProxy::Destroy()(context);

        LOG_INFO("Destroy result: {} ({})", magic_enum::enum_name(result), (UINT) result);

        // Set it back because context is not destroyed
        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _swapChainContext = context;
            return false;
        }
        else
        {
            _swapChainContextReady = false;
            State::Instance().currentFGSwapchain = nullptr;

            // A new context starts at XeFG's maximum count, so Dispatch sets the configured one again. The D3D9
            // presenter makes its swapchain again after exclusive fullscreen or a window change.
            if (Config::Instance()->DlssNrPresent.value_or_default() ||
                State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx9wDx12)
                _framesToInterpolate = -1;
            // Its XeLL context isn't read anymore
            InputCommon::release_xefg_xell();
        }
    }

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

        _width = desc->BufferDesc.Width;
        _height = desc->BufferDesc.Height;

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
        ResetPublishedState();
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    // When forcing XeLL, always tell XeFG that FG is active, even tho we don't send anything
    if (State::Instance().activeFgInput == FGInput::ForceXeLL)
    {
        XeFGProxy::SetEnabled()(_swapChainContext, true);
    }

    _gameCommandQueue = realQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;
    PublishInitializedCapacity();

    return true;
}

bool XeFG_Dx12::CreateSwapchain1Internal(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                         DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                         IDXGISwapChain1** swapChain)
{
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

        _width = desc->Width;
        _height = desc->Height;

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
        ResetPublishedState();
        PublishTelemetryFailure(Lemmylevni::Telemetry::Issue::XeFgInitialization);
        return false;
    }

    // When forcing XeLL, always tell XeFG that FG is active, even tho we don't send anything
    if (State::Instance().activeFgInput == FGInput::ForceXeLL)
    {
        XeFGProxy::SetEnabled()(_swapChainContext, true);
    }

    _gameCommandQueue = realQueue;
    _swapChain = *swapChain;
    _hwnd = hwnd;
    PublishInitializedCapacity();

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
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return; }
    LOG_DEBUG("");

    auto currentFeature = State::Instance().currentFeature;
    bool nativeAA = false;
    if (State::Instance().activeFgInput == FGInput::Upscaler && currentFeature != nullptr)
        nativeAA = currentFeature->RenderWidth() == currentFeature->DisplayWidth();

    const bool finalImageFlow = Config::Instance()->DlssNrPresent.value_or_default() &&
                                State::Instance().activeFgInput == FGInput::Upscaler && currentFeature == nullptr;

    if (!_interpolationFailed && _swapChainContext != nullptr && _fgContext != nullptr && !_isActive &&
        (IsLowResMV() || nativeAA || finalImageFlow ||
         (State::Instance().gameQuirks & GameQuirk::ForceFGRenderSizeMVs) ||
         Config::Instance()->FGXeFGIgnoreInitChecks.value_or_default()))
    {
        auto result = XeFGProxy::SetEnabled()(_swapChainContext, true);

        if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            _isActive = true;
            _lastDispatchedFrame = 0;
            _generationOff = false;

            // FG back on: Dynamic MFG starts its averages over but keeps what it learned
            _dynamicCount.Restart();
            _dynamicCap.Reset();
        }

        LOG_INFO("SetEnabled: true, result: {} ({})", magic_enum::enum_name(result), (UINT) result);
    }
}

void XeFG_Dx12::Deactivate()
{
    LOG_DEBUG("");

    if (_isActive)
    {
        auto fIndex = GetIndex();
        if (!SubmitUICommandList((UINT) fIndex))
            LOG_ERROR("Failed to submit UI commands while deactivating XeFG");

        xefg_swapchain_result_t result = XEFG_SWAPCHAIN_RESULT_SUCCESS;

        if (_swapChainContext != nullptr)
        {
            result = XeFGProxy::SetEnabled()(_swapChainContext, false);
            if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                _isActive = false;
        }
        else
        {
            _isActive = false;
        }

        // Activate switches frame generation back on
        _generationOff = false;

        //_lastDispatchedFrame = 0;
        _waitingNewFrameData = false;

        LOG_INFO("SetEnabled: false, result: {} ({})", magic_enum::enum_name(result), (UINT) result);
    }
}

void XeFG_Dx12::DestroyFGContext()
{
    Deactivate();

    if (_fgContext != nullptr)
        _fgContext = nullptr;

    ReleaseObjects();
}

bool XeFG_Dx12::Shutdown()
{
    MenuOverlayDx::CleanupRenderTarget(true, NULL);

    if (_fgContext != nullptr)
        DestroyFGContext();

    ReleaseObjects();

    if (_swapChainContext != nullptr && !DestroySwapchainContext())
        return false;

    return true;
}

bool XeFG_Dx12::Dispatch()
{
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return false; }
    LOG_FUNC();

    UINT64 willDispatchFrame = 0;
    auto fIndex = GetDispatchIndex(willDispatchFrame);
    if (fIndex < 0)
        return false;

    if (_interpolationFailed || !IsActive() || IsPaused())
        return false;

    LOG_DEBUG("_frameCount: {}, willDispatchFrame: {}, fIndex: {}", _frameCount, willDispatchFrame, fIndex);

    if (!_resourceReady[fIndex].contains(FG_ResourceType::Depth) ||
        !_resourceReady[fIndex].at(FG_ResourceType::Depth) ||
        !_resourceReady[fIndex].contains(FG_ResourceType::Velocity) ||
        !_resourceReady[fIndex].at(FG_ResourceType::Velocity))
    {
        LOG_WARN("Depth or Velocity is not ready, skipping");
        return false;
    }

    auto& state = State::Instance();

    if (XeFGProxy::SetUiCompositionState() != nullptr &&
        Config::Instance()->FGXeFGUIComposition.value_or_default() != _uiComposition && IsUsingHudless(fIndex))
    {
        // To prevent XeLL issues
        LOG_DEBUG("UI Composition state changed {}, skipping rendering for 10 frames", _uiComposition);
        state.WAR_xefgRequestFGToggle = true;

        _uiComposition = Config::Instance()->FGXeFGUIComposition.value_or_default();

        auto uiState =
            _uiComposition ? XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED : XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED;

#ifndef DONT_USE_XMX
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

        auto uiResult = XeFGProxy::SetUiCompositionState()(_swapChainContext, uiState);

        if (uiResult != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            LOG_ERROR("SetUiCompositionState error: {} ({})", magic_enum::enum_name(uiResult), (UINT) uiResult);
    }

    if (XeFGProxy::SetNumInterpolatedFrames() != nullptr)
    {
        int targetCount = Config::Instance()->FGInterpolationCount(
            Config::Instance()->FGXeFGInterpolationCount.value_or_default());

        // No value set and not following the game through Streamline: games that create DLSS-G through raw NGX
        // report their multiplier directly. A game without an upscaler (NR without upscaling) has no multiplier to
        // follow, so auto is MFG with two generated frames, or 2X when the provider allows only one. XeFG also paces
        // one generated frame per frame badly on the D3D9 presenter (about 50 ms per rendered frame at 1920x1080,
        // against 18 ms with two)
        if (!Config::Instance()->FGFollowsGame() && !Config::Instance()->FGXeFGInterpolationCount.has_value())
        {
            if (const int gameCount = GameRequestedInterpolationCount(); gameCount > 0)
            {
                targetCount = gameCount;

                if (gameCount > _maxInterpolationCount)
                    LOG_WARN("Game requested interpolation count {} but max supported is {}, capping to max", gameCount,
                             _maxInterpolationCount);
            }
            else if (state.swapchainInteropApi == SwapchainInteropApi::Dx9wDx12 ||
                     (Config::Instance()->DlssNrPresent.value_or_default() && state.currentFeature == nullptr))
            {
                targetCount = 2;
            }
        }

        _requestedInterpolations.store(std::max(1, targetCount), std::memory_order_release);
        targetCount = _capacity.Target(targetCount);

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
                    _dynamicCap.Reset();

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

            if (_generationOff)
                SetGenerationOff(false);
        }

        // The cap is set every frame Dynamic runs, also a new FG context mustn't inherit it
        if (!dynamic)
            state.xefgDynamicCapFps = 0.0f;

        _dynamicActive = dynamic;

        if (_framesToInterpolate != targetCount)
        {
            LOG_INFO("Interpolation count changed {} -> {}", _framesToInterpolate, targetCount);

            // XeFG 3.x changes the count at the next frame, Dynamic MFG's own changes skip the FG toggle
            if (!dynamicChange)
                state.WAR_xefgRequestFGToggle = true;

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
            _framesToInterpolate = _capacity.Effective();
            _acceptedInterpolations.store(_framesToInterpolate, std::memory_order_release);
        }
    }

    // Workaround for wrong frame limit
    if (state.WAR_xefgRequestFGToggle)
    {
        state.WAR_xefgRequestFGToggle = false;

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();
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

    if (!_noHudless[fIndex])
    {
        auto res = &_frameResources[fIndex][FG_ResourceType::HudlessColor];
        if (res->validity != FG_ResourceValidity::ValidNow)
        {
            res->validity = FG_ResourceValidity::UntilPresentFromDispatch;
            res->frameIndex = fIndex;
            SetResource(res);
        }
    }

    if (!_noDistortionField[fIndex])
    {
        auto res = &_frameResources[fIndex][FG_ResourceType::Distortion];
        if (res->validity != FG_ResourceValidity::ValidNow)
        {
            res->validity = FG_ResourceValidity::UntilPresentFromDispatch;
            res->frameIndex = fIndex;
            SetResource(res);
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

    const XMVECTOR right = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraRight[fIndex]));
    const XMVECTOR up = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraUp[fIndex]));
    const XMVECTOR forward = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraForward[fIndex]));
    const XMVECTOR pos = XMLoadFloat3(reinterpret_cast<const XMFLOAT3*>(_cameraPosition[fIndex]));
    const auto basisDeterminant = XMVectorGetX(XMVector3Dot(right, XMVector3Cross(up, forward)));
    // /fp:fast can remove std::isfinite checks; inspect IEEE exponent bits instead.
    const auto finiteVector = [](const float* values)
    {
        for (int i = 0; i < 3; ++i)
            if ((std::bit_cast<uint32_t>(values[i]) & 0x7f800000u) == 0x7f800000u)
                return false;
        return true;
    };

    // Upscaler inputs have no camera transform. A valid basis, rather than a nonzero
    // position, identifies supplied camera data and also permits cameras at the origin.
    if (finiteVector(_cameraPosition[fIndex]) && finiteVector(_cameraRight[fIndex]) &&
        finiteVector(_cameraUp[fIndex]) && finiteVector(_cameraForward[fIndex]) &&
        (std::bit_cast<uint32_t>(basisDeterminant) & 0x7f800000u) != 0x7f800000u &&
        std::abs(basisDeterminant) > 0.00001f)
    {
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
        // XeFG requires a view matrix even when the input only supplies depth and motion.
        const auto view = XMMatrixIdentity();
        memcpy(constData.viewMatrix, view.r, sizeof(view));
    }

    if (Config::Instance()->FGXeFGDepthInverted.value_or_default())
        std::swap(_cameraNear[fIndex], _cameraFar[fIndex]);

    if (_infiniteDepth && _cameraFar[fIndex] > _cameraNear[fIndex])
        _cameraFar[fIndex] = std::numeric_limits<float>::infinity();
    else if (_infiniteDepth && _cameraNear[fIndex] > _cameraFar[fIndex])
        _cameraNear[fIndex] = std::numeric_limits<float>::infinity();

    // Cyberpunk seems to be sending LH so do the same
    // it also sends some extra data in usually empty spots but no idea what that is
    if (_cameraNear[fIndex] > 0.f && _cameraFar[fIndex] > 0.f &&
        !XMScalarNearEqual(_cameraVFov[fIndex], 0.0f, 0.00001f) &&
        !XMScalarNearEqual(_cameraAspectRatio[fIndex], 0.0f, 0.00001f))
    {
        if (XMScalarNearEqual(_cameraNear[fIndex], _cameraFar[fIndex], 0.00001f))
            _cameraFar[fIndex]++;

        auto projectionMatrix = XMMatrixPerspectiveFovLH(_cameraVFov[fIndex], _cameraAspectRatio[fIndex],
                                                         _cameraNear[fIndex], _cameraFar[fIndex]);
        memcpy(constData.projectionMatrix, projectionMatrix.r, sizeof(projectionMatrix));
    }
    else
    {
        LOG_WARN("Can't calculate projectionMatrix");
    }

    constData.jitterOffsetX = _jitterX[fIndex];
    constData.jitterOffsetY = _jitterY[fIndex];
    constData.motionVectorScaleX = _mvScaleX[fIndex];
    constData.motionVectorScaleY = _mvScaleY[fIndex];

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
        constData.frameRenderTime = static_cast<float>(frameRenderTime);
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

    auto frameId = LatencyFrameId(willDispatchFrame);
    if (frameId == 0) { Deactivate(); return false; }

    auto result = XeFGProxy::TagFrameConstants()(_swapChainContext, frameId, &constData);
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("TagFrameConstants error: {} ({})", magic_enum::enum_name(result), (UINT) result);

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();

        return false;
    }

    result = XeFGProxy::SetPresentId()(_swapChainContext, frameId);
    if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
    {
        LOG_ERROR("SetPresentId error: {} ({})", magic_enum::enum_name(result), (UINT) result);

        state.fgChanged = true;
        UpdateTarget();
        Deactivate();

        return false;
    }

    // When using Hudfix, we always copy hudless as swapchain size
    if (state.activeFgInput != FGInput::Upscaler)
    {
        uint32_t left = 0;
        uint32_t top = 0;

        if (_interpolationWidth[fIndex] == 0 && _interpolationHeight[fIndex] == 0)
        {
            LOG_WARN("Interpolation size is 0, using swapchain size");
            _interpolationWidth[fIndex] = state.currentSwapchainDesc.BufferDesc.Width;
            _interpolationHeight[fIndex] = state.currentSwapchainDesc.BufferDesc.Height;
        }
        else
        {
            auto calculatedLeft =
                ((int) state.currentSwapchainDesc.BufferDesc.Width - (int) _interpolationWidth[fIndex]) / 2;
            if (calculatedLeft > 0)
                left = Config::Instance()->FGRectLeft.value_or(_interpolationLeft[fIndex].value_or(calculatedLeft));

            auto calculatedTop =
                ((int) state.currentSwapchainDesc.BufferDesc.Height - (int) _interpolationHeight[fIndex]) / 2;
            if (calculatedTop > 0)
                top = Config::Instance()->FGRectTop.value_or(_interpolationTop[fIndex].value_or(calculatedTop));
        }

        LOG_DEBUG("SwapChain Res: {}x{}, Interpolation Res: {}x{}", state.currentSwapchainDesc.BufferDesc.Width,
                  state.currentSwapchainDesc.BufferDesc.Height, _interpolationWidth[fIndex],
                  _interpolationHeight[fIndex]);

        xefg_swapchain_d3d12_resource_data_t backbuffer = {};
        backbuffer.type = XEFG_SWAPCHAIN_RES_BACKBUFFER;
        backbuffer.validity = XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT;
        backbuffer.resourceBase = { (UINT) Config::Instance()->FGRectLeft.value_or(left),
                                    (UINT) Config::Instance()->FGRectTop.value_or(top) };
        backbuffer.resourceSize = { static_cast<uint32_t>(
                                        Config::Instance()->FGRectWidth.value_or(_interpolationWidth[fIndex])),
                                    (UINT) Config::Instance()->FGRectHeight.value_or(_interpolationHeight[fIndex]) };

        result = XeFGProxy::D3D12TagFrameResource()(_swapChainContext, (ID3D12CommandList*) 1, frameId, &backbuffer);

        if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("D3D12TagFrameResource Backbuffer error: {} ({})", magic_enum::enum_name(result), (UINT) result);

            state.fgChanged = true;
            UpdateTarget();
            Deactivate();
        }
    }

    LOG_DEBUG("Result: Ok");

    return true;
}

void* XeFG_Dx12::FrameGenerationContext() { return _fgContext; }

void* XeFG_Dx12::SwapchainContext() { return _swapChainContext; }

XeFG_Dx12::~XeFG_Dx12() { Shutdown(); }

bool XeFG_Dx12::SetInterpolatedFrameCount(UINT interpolatedFrameCount) { return true; }

void XeFG_Dx12::SetGenerationOff(bool off)
{
    if (_swapChainContext == nullptr || XeFGProxy::SetEnabled() == nullptr)
        return;

#ifndef DONT_USE_XMX
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
#endif // !DONT_USE_XMX

    // Only frame generation: OptiScaler's FG stays active and keeps dispatching, XeFG keeps its count
    const auto result = XeFGProxy::SetEnabled()(_swapChainContext, !off);

    if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS)
        _generationOff = off;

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

    OwnedLockGuard lock(Mutex, 555);

    EvaluateStateUnderLock(device, fgConstants);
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

    _infiniteDepth = static_cast<bool>(fgConstants.flags & FG_Flags::InfiniteDepth);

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
        else if (state.fgChanged)
        {
            LOG_DEBUG("FGChanged");
            Deactivate();

            // Pause for 10 frames
            UpdateTarget();

            // Destroy if Swapchain has a change destroy FG Context too
            if (state.scChanged)
                DestroyFGContext();
        }

        if (_fgContext != nullptr && State::Instance().activeFgInput == FGInput::Upscaler && !IsPaused() && !IsActive())
            Activate();
    }
    else
    {
        LOG_DEBUG("!FGEnabled");
        Deactivate();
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

        // Release FG mutex
        if (Mutex.getOwner() == 2)
            Mutex.unlockThis(2);
    }

    state.scChanged = false;
}

void XeFG_Dx12::ReleaseObjects()
{
    for (size_t i = 0; i < BUFFER_COUNT; i++)
    {
        SAFE_RELEASE(_uiCommandAllocator[i]);
        SAFE_RELEASE(_uiCommandList[i]);
        SAFE_RELEASE(_scCommandAllocator[i]);
        SAFE_RELEASE(_scCommandList[i]);

        // Reset command list state
        _scCommandListResetted[i] = false;
        _scAllocatorFenceValues[i] = 0;

        _uiCommandListResetted[i] = false;
        _uiAllocatorFenceValues[i] = 0;
    }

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
        ID3D12CommandAllocator* allocator = nullptr;
        ID3D12GraphicsCommandList* cmdList = nullptr;
        ID3D12CommandQueue* cmdQueue = nullptr;

        // FG
        for (size_t i = 0; i < BUFFER_COUNT; i++)
        {
            // Reset command list state
            _scCommandListResetted[i] = false;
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
            if (CheckForRealObject(__FUNCTION__, _uiCommandAllocator[i], (IUnknown**) &allocator))
                _uiCommandAllocator[i] = allocator;

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _uiCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_uiCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _uiCommandList[i]->SetName(std::format(L"_uiCommandList[{}]", i).c_str());
            if (CheckForRealObject(__FUNCTION__, _uiCommandList[i], (IUnknown**) &cmdList))
                _uiCommandList[i] = cmdList;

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
            if (CheckForRealObject(__FUNCTION__, _scCommandAllocator[i], (IUnknown**) &allocator))
                _scCommandAllocator[i] = allocator;

            result = InDevice->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _scCommandAllocator[i], NULL,
                                                 IID_PPV_ARGS(&_scCommandList[i]));
            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandList _hudlessCommandList[{}]: {:X}", i, (unsigned long) result);
                break;
            }
            _scCommandList[i]->SetName(std::format(L"_scCommandList[{}]", i).c_str());
            if (CheckForRealObject(__FUNCTION__, _scCommandList[i], (IUnknown**) &cmdList))
                _scCommandList[i] = cmdList;

            result = _scCommandList[i]->Close();
            if (result != S_OK)
            {
                LOG_ERROR("_scCommandList[{}]->Close: {:X}", i, (unsigned long) result);
                break;
            }

            if (_scFence == nullptr)
            {
                result = InDevice->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_scFence));
                if (FAILED(result))
                {
                    LOG_ERROR("Create SC fence failed: {:X}", (UINT) result);
                    break;
                }
            }

            if (_scFenceEvent == nullptr)
            {
                _scFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
                if (_scFenceEvent == nullptr)
                {
                    LOG_ERROR("CreateEvent for SC fence failed");
                    break;
                }
            }
        }

    } while (false);
}

bool XeFG_Dx12::Present()
{
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return false; }
    auto fIndex = GetIndexWillBeDispatched();
    if (fIndex < 0 || fIndex >= BUFFER_COUNT)
        return false;
    LOG_DEBUG("fIndex: {}", fIndex);

    if (Config::Instance()->FGDrawUIOverFG.value_or_default())
    {
        auto ui = GetResource(FG_ResourceType::UIColor, fIndex);
        if (ui && (ui->validity == FG_ResourceValidity::UntilPresent ||
                   ui->validity == FG_ResourceValidity::UntilPresentFromDispatch))
        {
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
                    auto commandList = GetSCCommandList(fIndex);
                    if (commandList == nullptr)
                        return false;
                    _renderUI->Dispatch((IDXGISwapChain3*) _swapChain, commandList, ui->GetResource(), ui->state);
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
            auto hudless = GetResource(FG_ResourceType::HudlessColor, fIndex);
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
                        auto commandList = GetSCCommandList(fIndex);
                        if (commandList == nullptr)
                            return false;
                        _hudlessCompare->Dispatch((IDXGISwapChain3*) _swapChain, commandList, hudless->GetResource(),
                                                  hudless->state);
                    }
                }
            }
            else if (!hudless)
            {
                LOG_WARN("Hudless resource is nullptr");
            }
        }
    }

    bool result = false;

    // if (IsActive() && !IsPaused())
    {
        if (!SubmitUICommandList((UINT) fIndex))
            return false;

        if (_scCommandListResetted[fIndex])
        {
            LOG_DEBUG("Executing _scCommandList[{}]: {:X}", fIndex, (size_t) _scCommandList[fIndex]);
            auto closeResult = _scCommandList[fIndex]->Close();

            if (closeResult == S_OK)
                _gameCommandQueue->ExecuteCommandLists(1, (ID3D12CommandList**) &_scCommandList[fIndex]);
            else
                LOG_ERROR("_scCommandList[{}]->Close() error: {:X}", fIndex, (UINT) closeResult);

            _scCommandListResetted[fIndex] = false;
        }
    }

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

bool XeFG_Dx12::SetResource(Dx12Resource* inputResource)
{
    if (!LegacyLatency::CheckTimelineOwner()) { Deactivate(); return false; }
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

    auto& type = inputResource->type;

    std::unique_lock<std::shared_mutex> lock(_resourceMutex[fIndex]);

    // This is mostly useful for cases where the user has manually set validity as ValidNow
    if (!inputResource->cmdList && inputResource->validity != FG_ResourceValidity::UntilPresent &&
        inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
    {
        LOG_WARN("XeFG needs cmdList for ValidNow resources, YOLOing");
        inputResource->validity = FG_ResourceValidity::UntilPresent;
    }

    if (type == FG_ResourceType::HudlessColor)
    {
        if (Config::Instance()->FGDisableHudless.value_or_default())
            return false;

        // Making a copy if it's just valid now to be able to use it later
        if (State::Instance().fgHudlessCompare && inputResource->validity == FG_ResourceValidity::ValidNow)
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;

        if (!_noHudless[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }

        if (!_noHudless[fIndex] && Config::Instance()->FGOnlyAcceptFirstHudless.value_or_default() &&
            inputResource->validity != FG_ResourceValidity::UntilPresentFromDispatch)
        {
            return false;
        }
    }

    if (type == FG_ResourceType::UIColor)
    {
        if (Config::Instance()->FGDisableUI.value_or_default())
            return false;

        // Making a copy if it's just valid now
        if (Config::Instance()->FGDrawUIOverFG.value_or_default() &&
            inputResource->validity == FG_ResourceValidity::ValidNow)
        {
            inputResource->validity = FG_ResourceValidity::ValidButMakeCopy;
        }

        if (!_noUi[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }
    }

    if (type == FG_ResourceType::Distortion)
    {
        if (!_noDistortionField[fIndex] && (_frameResources[fIndex][type].validity == FG_ResourceValidity::ValidNow))
        {
            return false;
        }
    }

    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) && _frameResources[fIndex].contains(type))
    {
        return false;
    }

    if (inputResource->cmdList == nullptr && inputResource->validity == FG_ResourceValidity::ValidNow)
    {
        LOG_ERROR("{}, validity == ValidNow but cmdList is nullptr!", magic_enum::enum_name(type));
        return false;
    }

    if (type == FG_ResourceType::Distortion)
    {
        LOG_TRACE("Distortion field is not supported by XeFG");
        return false;
    }

    auto fResource = &_frameResources[fIndex][type];
    fResource->type = type;
    fResource->state = inputResource->state;
    fResource->validity = inputResource->validity;
    fResource->resource = inputResource->resource;
    fResource->top = inputResource->top;
    fResource->left = inputResource->left;
    fResource->width = inputResource->width;
    fResource->height = inputResource->height;
    fResource->cmdList = inputResource->cmdList;

    auto willFlip = State::Instance().activeFgInput == FGInput::Upscaler &&
                    Config::Instance()->FGResourceFlip.value_or_default() &&
                    (type == FG_ResourceType::Velocity || type == FG_ResourceType::Depth);

    // Resource flipping
    if (willFlip && _device != nullptr)
        FlipResource(fResource);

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
                    return false;
                }

                _depthInvert->SetBufferState(cmdList, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);

                if (_depthInvert->Dispatch(cmdList, fResource->GetResource(), _depthInvert->Buffer()))
                {
                    fResource->copy = _depthInvert->Buffer();
                }

                _depthInvert->SetBufferState(cmdList, fResource->state);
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

        if (!CopyResource(inputResource->cmdList, inputResource->resource, &copyOutput, inputResource->state))
        {
            LOG_ERROR("{}, CopyResource error!", magic_enum::enum_name(type));
            return false;
        }

        _resourceCopy[fIndex][type] = copyOutput;
        _resourceCopy[fIndex][type]->SetName(std::format(L"_resourceCopy[{}][{}]", fIndex, (UINT) type).c_str());
        fResource->copy = copyOutput;
        fResource->state = D3D12_RESOURCE_STATE_COPY_DEST;

        fResource->validity = FG_ResourceValidity::UntilPresent;
    }

    if (type == FG_ResourceType::UIColor)
        _noUi[fIndex] = false;
    else if (type == FG_ResourceType::Distortion)
        _noDistortionField[fIndex] = false;
    else if (type == FG_ResourceType::HudlessColor)
        _noHudless[fIndex] = false;

    if ((type == FG_ResourceType::Depth || type == FG_ResourceType::Velocity) ||
        fResource->validity != FG_ResourceValidity::UntilPresent)
    {
        fResource->validity = (fResource->validity != FG_ResourceValidity::ValidNow || willFlip)
                                  ? FG_ResourceValidity::UntilPresent
                                  : FG_ResourceValidity::ValidNow;

        if (type == FG_ResourceType::HudlessColor)
        {
            static DXGI_FORMAT lastFormat[BUFFER_COUNT] = {};
            auto desc = fResource->GetResource()->GetDesc();

            if (lastFormat[fIndex] != DXGI_FORMAT_UNKNOWN && lastFormat[fIndex] != desc.Format)
            {
                State::Instance().fgChanged = true;
                return false;
            }

            lastFormat[fIndex] = desc.Format;
        }

        xefg_swapchain_d3d12_resource_data_t resourceParam = GetResourceData(type, fIndex);

        // SDK version 2.1.1 fixes those issues
        if (version < feature_version { 1, 2, 2 })
        {
            // HACK: XeFG docs lie and cmd list is technically required as it checks for it
            // But it doesn't seem to use it when the validity is UNTIL_NEXT_PRESENT
            // https://github.com/intel/xess/issues/45
            if (fResource->cmdList == nullptr && resourceParam.validity == XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT)
                fResource->cmdList = (ID3D12GraphicsCommandList*) 1;

            // HACK: XeFG seems to crash if the resource is in COPY_SOURCE state
            // even though the docs say it's the preferred state
            // https://github.com/intel/xess/issues/47
            if (inputResource->state == D3D12_RESOURCE_STATE_COPY_SOURCE)
            {
                ResourceBarrier(inputResource->cmdList, inputResource->resource, inputResource->state,
                                D3D12_RESOURCE_STATE_COPY_DEST);

                resourceParam.incomingState = D3D12_RESOURCE_STATE_COPY_DEST;
            }
        }

        int indexDiff = GetIndex() - fIndex;
        if (indexDiff < 0)
            indexDiff += BUFFER_COUNT;

        // We will us UI color later with Render UI
        if (type != FG_ResourceType::UIColor ||
            (XeFGProxy::SetUiCompositionState() != nullptr || Config::Instance()->FGDrawUIOverFG.value_or_default()))
        {
            auto frameId = LatencyFrameId(_frameCount - indexDiff);
            if (frameId == 0) { Deactivate(); return false; }
            auto result =
                XeFGProxy::D3D12TagFrameResource()(_swapChainContext, fResource->cmdList, frameId, &resourceParam);
            LOG_DEBUG("D3D12TagFrameResource, frameId: {}, type: {} result: {} ({})", frameId,
                      magic_enum::enum_name(type), magic_enum::enum_name(result), (int32_t) result);

            if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                State::Instance().fgChanged = true;
                UpdateTarget();
                Deactivate();

                return false;
            }
        }

        // Potentially we don't need to restore but do it just to be safe
        if (inputResource->state == D3D12_RESOURCE_STATE_COPY_SOURCE)
        {
            ResourceBarrier(inputResource->cmdList, inputResource->resource, D3D12_RESOURCE_STATE_COPY_DEST,
                            inputResource->state);
        }

        SetResourceReady(type, fIndex);
    }

    LOG_TRACE("_frameResources[{}][{}]: {:X}", fIndex, magic_enum::enum_name(type), (size_t) fResource->GetResource());

    return true;
}

void XeFG_Dx12::SetCommandQueue(FG_ResourceType type, ID3D12CommandQueue* queue) { _gameCommandQueue = queue; }

bool XeFG_Dx12::ReleaseSwapchain(HWND hwnd)
{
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

    if (!State::Instance().isShuttingDown)
    {
        if (_swapChainContext != nullptr && !DestroySwapchainContext())
        {
            if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
                Mutex.unlockThis(1);
            return false;
        }

        State::Instance().currentFGSwapchain = nullptr;
        _swapChainContext = nullptr;
    }

    ReleaseObjects();

    if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
    {
        LOG_TRACE("Releasing Mutex: {}", Mutex.getOwner());
        Mutex.unlockThis(1);
    }

    return true;
}

void XeFG_Dx12::ResetPublishedState()
{
    _dynamicSamples.Reset();
    const auto key = reinterpret_cast<std::uintptr_t>(_swapChainContext);
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Native).ResetContext(key);
    Lemmylevni::Telemetry::For(Lemmylevni::Telemetry::Route::Dx9Host).ResetContext(key);
    _capacityReady = false;
    _publishedCapacity.store(0, std::memory_order_release);
    _requestedInterpolations.store(0, std::memory_order_release);
    _acceptedInterpolations.store(0, std::memory_order_release);
    _lastPresentedFrames.store(0, std::memory_order_release);
}

void XeFG_Dx12::PublishInitializedCapacity()
{
    // An interposer may change the init request. Use the allocation the SDK
    // actually accepted; that immutable maximum bounds every later count call.
    xefg_swapchain_d3d12_init_params_t applied {};
    const auto query = XeFGProxy::D3D12GetInitializationParameters();
    const bool confirmed = query != nullptr &&
        query(_swapChainContext, &applied) == XEFG_SWAPCHAIN_RESULT_SUCCESS &&
        applied.maxInterpolatedFrames > 0 && applied.maxInterpolatedFrames <= INT_MAX;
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

xefg::PresentTicket XeFG_Dx12::CapturePresentTicket()
{
    return _dynamicSamples.Capture(reinterpret_cast<std::uintptr_t>(_swapChainContext),
                                   AcceptedInterpolationCount(), IsActive() && !IsPaused() && !_generationOff);
}

void XeFG_Dx12::PublishPresentStatus(const xefg::PresentTicket& ticket, xefg_swapchain_result_t result,
                                   const xefg_swapchain_present_status_t& status)
{
    if (!_dynamicSamples.Matches(ticket)) return;
    // framesPresented is the SDK's number sent to present, not a request or a
    // claim that the display scanned them out. Failed queries remain unknown.
    _lastPresentedFrames.store(result == XEFG_SWAPCHAIN_RESULT_SUCCESS ? status.framesPresented : 0,
                               std::memory_order_release);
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

void XeFG_Dx12::PublishTelemetryPresent(const xefg::PresentTicket& ticket, bool presentSucceeded, xefg_swapchain_result_t result,
                                      const xefg_swapchain_present_status_t& status)
{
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
        static_cast<int>(result == XEFG_SWAPCHAIN_RESULT_SUCCESS ? status.frameGenResult : result));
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
