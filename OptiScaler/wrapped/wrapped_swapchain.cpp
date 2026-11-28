#include "pch.h"
#include <misc/StageTiming103.h>
#include <diagnostics/HostProgress.h>
#include <framegen/HostFgSwitch.h>
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <legacy_motion/native/diagnostics/NativeDebugMaintenance103.h>
#include <framegen/dlssg/DLSSG_Dx12.h>
#include <framegen/nvngx/DanielSwapchainInterop.h>
#include <dlssnr/backend/LegacyFrameSource.h>
#include "wrapped_swapchain.h"
#include <hooks/DxgiSwapchainSizing.h>

#include <Util.h>
#include <Config.h>

#include <nvapi/fakenvapi.h>
#include <hooks/Reflex_Hooks.h>
#include <hooks/D3D12_Hooks.h>
#include <dlssnr/backend/Selector.h>
#include <dlssnr/amd/AmdBridge.h>
#include <dlssnr/amd/AmdPreSr.h>
#include <dlssnr/amd/PresentExperimental.h>
#include <dlssnr/submission/SubmissionHooks.h>
#include <with_dx12/dx11_with_dx12_sync.h>

#include <menu/menu_overlay_dx.h>

#include <misc/FrameLimit.h>
#include <misc/DeferredRelease.h>

#include <d3d11.h>
#include <d3d12.h>
#include <misc/IdentifyGpu.h>
#include <low_latency/input/input_common.h>
#include <low_latency/ProducerFrameRoleDxgi.h>
#include <inputs/FG/XeFG_Inputs_Dx12.h>

#include <magic_enum.hpp>
#include <optional>

#include <low_latency/input/input_antilag2.h>

#ifdef DXGI_DEBUG_ENABLED
#include <magic_enum.hpp>
#include <dxgidebug.h>

#pragma comment(lib, "dxguid.lib")

#ifdef ENABLE_DEBUG_LAYER_DX12
#include <d3d12sdklayers.h>
#endif
#endif

#pragma intrinsic(_ReturnAddress)

// Used RenderDoc's wrapped object as referance
// https://github.com/baldurk/renderdoc/blob/v1.x/renderdoc/driver/dxgi/dxgi_wrapped.cpp

static int scCount = 0;
static UINT64 _frameCounter = 0;
static double _lastFrameTime = 0;
static bool _dx11Device = false;
static bool _dx12Device = false;

const GUID IID_IUnwrappedDXGISwapChain = {
    0xe8a33b4a, 0x1405, 0x424c, { 0xae, 0x88, 0xd, 0x3e, 0x9d, 0x46, 0xc9, 0x14 }
};


static void UpdateOutputColorSpace(DXGI_COLOR_SPACE_TYPE colorSpace)
{
    auto& state = State::Instance();

    OutputColorSpace info {};
    info.dxgiColorSpace = colorSpace;

    switch (colorSpace)
    {
        // ------------------------------------------------------------
        // SDR / Rec.709
        // ------------------------------------------------------------

    case DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709:
        info.transfer = ColorTransfer::SRGB;
        info.primaries = ColorPrimaries::Rec709;
        info.range = ColorRange::Full;
        info.model = ColorModel::RGB;
        info.valid = true;

        break;

    case DXGI_COLOR_SPACE_RGB_STUDIO_G22_NONE_P709:
        info.transfer = ColorTransfer::SRGB;
        info.primaries = ColorPrimaries::Rec709;
        info.range = ColorRange::Studio;
        info.model = ColorModel::RGB;
        info.valid = true;

        break;

        // ------------------------------------------------------------
        // scRGB / linear Rec.709
        // ------------------------------------------------------------

    case DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709:
        info.transfer = ColorTransfer::Linear;
        info.primaries = ColorPrimaries::Rec709;
        info.range = ColorRange::Full;
        info.model = ColorModel::RGB;
        info.valid = true;

        break;

        // ------------------------------------------------------------
        // HDR10 / PQ / Rec.2020
        // ------------------------------------------------------------

    case DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020:
        info.transfer = ColorTransfer::PQ;
        info.primaries = ColorPrimaries::Rec2020;
        info.range = ColorRange::Full;
        info.model = ColorModel::RGB;
        info.valid = true;

        break;

    case DXGI_COLOR_SPACE_RGB_STUDIO_G2084_NONE_P2020:
        info.transfer = ColorTransfer::PQ;
        info.primaries = ColorPrimaries::Rec2020;
        info.range = ColorRange::Studio;
        info.model = ColorModel::RGB;
        info.valid = true;

        break;

    case DXGI_COLOR_SPACE_YCBCR_STUDIO_G2084_LEFT_P2020:
    case DXGI_COLOR_SPACE_YCBCR_STUDIO_G2084_TOPLEFT_P2020:
        info.transfer = ColorTransfer::PQ;
        info.primaries = ColorPrimaries::Rec2020;
        info.range = ColorRange::Studio;
        info.model = ColorModel::YCbCr;
        info.valid = true;

        break;

        // ------------------------------------------------------------
        // HLG / Rec.2020
        // ------------------------------------------------------------

    case DXGI_COLOR_SPACE_YCBCR_FULL_GHLG_TOPLEFT_P2020:
        info.transfer = ColorTransfer::HLG;
        info.primaries = ColorPrimaries::Rec2020;
        info.range = ColorRange::Full;
        info.model = ColorModel::YCbCr;
        info.valid = true;

        break;

    case DXGI_COLOR_SPACE_YCBCR_STUDIO_GHLG_TOPLEFT_P2020:
        info.transfer = ColorTransfer::HLG;
        info.primaries = ColorPrimaries::Rec2020;
        info.range = ColorRange::Studio;
        info.model = ColorModel::YCbCr;
        info.valid = true;

        break;

        // ------------------------------------------------------------
        // Unknown / unsupported
        // ------------------------------------------------------------

    default:
        info.transfer = ColorTransfer::Unknown;
        info.primaries = ColorPrimaries::Unknown;
        info.range = ColorRange::Unknown;
        info.model = ColorModel::Unknown;
        info.valid = false;

        break;
    }

    state.outputColorSpace = info;

    LOG_INFO("Output color space updated: DXGI: {}, Transfer: {}, Primaries: {}, Range: {}, Model: {}, Valid: {}",
             magic_enum::enum_name(info.dxgiColorSpace), magic_enum::enum_name(info.transfer),
             magic_enum::enum_name(info.primaries), magic_enum::enum_name(info.range),
             magic_enum::enum_name(info.model), info.valid);
}

HRESULT WrappedIDXGISwapChain4::WaitForGPUIdle(DWORD milliseconds)
{
    if (_isD3D11) return S_OK; // No D3D12 work is owned by this D3D11 chain.
    if (!_retired)
    {
        auto& state = State::Instance();
        // Provider wrappers may be constructed with a device rather than a queue.
        // Only this chain's provider can supply its producer queue, never the global last queue.
        if ((state.currentWrappedSwapchain == this || state.currentFGSwapchain == this) &&
            state.currentFG && state.currentFG->Hwnd() == _handle)
            if (auto* queue = state.currentFG->GetCommandQueue()) _idleQueues.Add(queue);
    }
    return _retired ? _idleQueues.Poll() : _idleQueues.Wait(milliseconds);
}

#ifdef DXGI_DEBUG_ENABLED
void ReportDXGILiveObjects()
{
    IDXGIDebug1* dxgiDebug = nullptr;

    if (SUCCEEDED(DXGIGetDebugInterface1(0, IID_PPV_ARGS(&dxgiDebug))))
    {
        dxgiDebug->ReportLiveObjects(DXGI_DEBUG_ALL, DXGI_DEBUG_RLO_ALL);
        dxgiDebug->Release();
    }
}

void ReadDxgiInfoQueue()
{
    IDXGIInfoQueue* dxgiInfoQueue = nullptr;
    if (DXGIGetDebugInterface1(0, IID_PPV_ARGS(&dxgiInfoQueue)) == S_OK)
    {
        UINT64 msgCount = dxgiInfoQueue->GetNumStoredMessages(DXGI_DEBUG_ALL);
        for (UINT64 i = 0; i < msgCount; ++i)
        {
            SIZE_T msgLen = 0;
            dxgiInfoQueue->GetMessage(DXGI_DEBUG_ALL, i, nullptr, &msgLen);
            std::vector<char> buf(msgLen);
            auto* msg = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(buf.data());
            dxgiInfoQueue->GetMessage(DXGI_DEBUG_ALL, i, msg, &msgLen);

            auto description = std::string(msg->pDescription, msg->DescriptionByteLength);
            LOG_DEBUG("DXGI Debug Message: Category: {}, Severity: {}, ID: {}, Description: {}",
                      magic_enum::enum_name(msg->Category), magic_enum::enum_name(msg->Severity), msg->ID, description);
        }
    }
}

#ifdef ENABLE_DEBUG_LAYER_DX12
void ReportD3D12LiveObjects(ID3D12Device* device)
{
    ID3D12DebugDevice* debugDevice = nullptr;

    if (SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&debugDevice))))
    {
        debugDevice->ReportLiveDeviceObjects(D3D12_RLDO_DETAIL | D3D12_RLDO_IGNORE_INTERNAL);
        debugDevice->Release();
    }
}
#endif
#endif

static HRESULT LocalPresent(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags,
                            const DXGI_PRESENT_PARAMETERS* pPresentParameters, IUnknown* pDevice, HWND hWnd, bool isUWP,
                            IUnknown* nativeOwner)
{
    ProducerFrameRole::Scope::Boundary producerBoundary;
    if (State::Instance().isShuttingDown)
    {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(pSwapChain);
        if (pPresentParameters == nullptr)
            return pSwapChain->Present(SyncInterval, Flags);
        else
            return ((IDXGISwapChain1*) pSwapChain)->Present1(SyncInterval, Flags, pPresentParameters);
    }

    // This lock will delay/prevent release of buffers while present is ongoing
    std::shared_lock<std::shared_mutex> dx11wDx12PresentLock(Dx11wDx12Sync::PresentResizeMutex(), std::defer_lock);
    if (State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 &&
        (State::Instance().activeFgOutput == FGOutput::XeFG ||
         (State::Instance().activeFgOutput == FGOutput::DLSSG && HostFgSwitch::Control.Available())))
    {
        if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0)
        {
            // Reject before frame preparation; the outer swapchain lease does
            // not cover the bridge's independently held resize gate.
            if (!dx11wDx12PresentLock.try_lock())
                return DXGI_ERROR_WAS_STILL_DRAWING;
        }
        else
            dx11wDx12PresentLock.lock();
    }

    LOG_DEBUG("{}", _frameCounter);

    HRESULT presentResult;

    auto willPresent = (Flags & DXGI_PRESENT_TEST) == 0;

    if (willPresent)
    {
        double ftDelta = 0.0;

        auto now = Util::MillisecondsNow();

        if (_lastFrameTime != 0)
            ftDelta = now - _lastFrameTime;

        _lastFrameTime = now;
        State::Instance().presentFrameTime = ftDelta;

        if (State::Instance().currentFG == nullptr)
            State::Instance().lastFGFrameTime = ftDelta;

        LOG_DEBUG("SyncInterval: {}, Flags: {:X}, Frametime: {:0.3f} ms", SyncInterval, Flags, ftDelta);

        // Update swapchain info evey frame
        if (pSwapChain->GetDesc(&State::Instance().currentSwapchainDesc) != S_OK)
            LOG_WARN("Can't get swapchain desc!");
    }

    ID3D11Device* device = nullptr;
    ID3D12Device* device12 = nullptr;
    ID3D12CommandQueue* cq = nullptr;

    bool isD3D11 = false;

    // try to obtain directx objects and find the path
    if (pDevice->QueryInterface(IID_PPV_ARGS(&device)) == S_OK)
    {
        isD3D11 = true;
        device->Release();

        if (!_dx11Device)
            LOG_DEBUG("D3D11Device captured");

        _dx11Device = true;
        State::Instance().swapchainApi = DX11;
        State::Instance().currentD3D11Device = device;
    }
    else if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) == S_OK)
    {
        cq->Release();

        if (!_dx12Device)
            LOG_DEBUG("D3D12CommandQueue captured");

        ID3D12CommandQueue* realQueue = nullptr;
        if (Util::CheckForRealObject(__FUNCTION__, cq, (IUnknown**) &realQueue))
            cq = realQueue;

        State::Instance().swapchainApi = DX12;

        if (State::Instance().currentCommandQueue == nullptr)
            State::Instance().currentCommandQueue = cq;

        if (cq->GetDevice(IID_PPV_ARGS(&device12)) == S_OK)
        {
            device12->Release();

            if (!_dx12Device)
                LOG_DEBUG("D3D12Device captured");

            _dx12Device = true;

            State::Instance().currentD3D12Device = device12;
            D3D12Hooks::HookDevice(device12);
        }
    }

    auto fg = State::Instance().currentFG;
    if (willPresent && fg != nullptr)
        ReflexHooks::update(fg->IsActive(), false);
    else
        ReflexHooks::update(false, false);

    InputCommon::update();

    // Upscaler GPU time computation
    if (willPresent && (fg == nullptr || !fg->IsActive() || fg->IsPaused()))
    {
        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)
        {
            std::optional<double> upscalerTimeOpt {};

            // If using DX11 with DX12 interop
            if (State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx11wDx12)
            {
                if (State::Instance().currentD3D11Device != nullptr &&
                    (currentFeature->Api() == API::DX11 || currentFeature->IsWithDx12()))
                {
                    ID3D11DeviceContext* context = nullptr;
                    State::Instance().currentD3D11Device->GetImmediateContext(&context);

                    if (upscalerTimeOpt = currentFeature->ReadUpscalerTime(context); upscalerTimeOpt.has_value())
                        currentFeature->ReadDetailedGpuTimes(context, State::Instance().detailedGpuTimes);

                    context->Release();
                }
            }
            // If DX12
            else if (cq != nullptr && currentFeature->Api() == API::DX12 && !currentFeature->IsWithDx12())
            {
                if (upscalerTimeOpt = currentFeature->ReadUpscalerTime(cq); upscalerTimeOpt.has_value())
                    currentFeature->ReadDetailedGpuTimes(cq, State::Instance().detailedGpuTimes);
            }
            // If DX11
            else if (device != nullptr && (currentFeature->Api() == API::DX11 || currentFeature->IsWithDx12()))
            {
                ID3D11DeviceContext* context = nullptr;
                device->GetImmediateContext(&context);

                if (upscalerTimeOpt = currentFeature->ReadUpscalerTime(context); upscalerTimeOpt.has_value())
                    currentFeature->ReadDetailedGpuTimes(context, State::Instance().detailedGpuTimes);

                context->Release();
            }

            if (upscalerTimeOpt.has_value())
            {
                auto upscalerTime = upscalerTimeOpt.value();
                // filter out possibly wrong measured high values
                if (upscalerTime < 100.0)
                {
                    State::Instance().frameTimeMutex.lock();
                    State::Instance().upscaleTimes.push_back(upscalerTime);
                    State::Instance().upscaleTimes.pop_front();
                    State::Instance().frameTimeMutex.unlock();
                }
            }
        }
    }

    // Fallback when FGPresent is not hooked for V-sync
    if (willPresent && Config::Instance()->ForceVsync.has_value())
    {
        LOG_DEBUG("ForceVsync: {}, VsyncInterval: {}, SCAllowTearing: {}, realExclusiveFullscreen: {}",
                  Config::Instance()->ForceVsync.value(), Config::Instance()->VsyncInterval.value_or_default(),
                  State::Instance().SCAllowTearing, State::Instance().realExclusiveFullscreen);

        if (!Config::Instance()->ForceVsync.value())
        {
            SyncInterval = 0;

            if (State::Instance().SCAllowTearing && !State::Instance().realExclusiveFullscreen)
            {
                LOG_DEBUG("Adding DXGI_PRESENT_ALLOW_TEARING");
                Flags |= DXGI_PRESENT_ALLOW_TEARING;
            }
        }
        else
        {
            // Remove allow tearing
            SyncInterval = Config::Instance()->VsyncInterval.value_or_default();

            if (SyncInterval < 1)
                SyncInterval = 1;

            LOG_DEBUG("Removing DXGI_PRESENT_ALLOW_TEARING");
            Flags &= ~DXGI_PRESENT_ALLOW_TEARING;
        }

        LOG_DEBUG("Final SyncInterval: {}", SyncInterval);
    }

    ID3D12CommandQueue* fgPresentQueue = nullptr;
    uint32_t fgFrameMultiplier = 1;
    bool dlssgPresentNotification = false;
    bool fgPresentNotified = false;

    if (willPresent)
    {
        // Tick feature to let it know if it's frozen
        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)
        {
            if (auto currentFg = State::Instance().currentFG; currentFg != nullptr)
                currentFeature->TickFrozenCheck(std::max(currentFg->GetInterpolatedFrameCount(), 1u));
            else
                currentFeature->TickFrozenCheck();
        }

        // Draw overlay
        Lemmylevni::Diagnostics::HostProgress::Call(
            Lemmylevni::Diagnostics::HostProgress::Phase::CoreOverlay,
            [&] { MenuOverlayDx::Present(pSwapChain, SyncInterval, Flags, pPresentParameters, pDevice, hWnd, isUWP, nativeOwner); });

        if (State::Instance().activeFgOutput == FGOutput::FSRFG || State::Instance().activeFgOutput == FGOutput::XeFG)
        {
            auto fgIsActive = fg != nullptr && fg->IsActive() && !fg->IsPaused();
            InputAntiLag2::injectAl2Context(pSwapChain, fgIsActive);

            // For the Reflex output (and AntiLag 2 with XeFG), the generated and real frames' presents as DLSSG
            // reports them
            // A paused XeFG producer can still present its original output.
            // Its explicit role must clear the previous generated-frame hint;
            // activity only controls the requested multiplier, not that fact.
            const bool xefgTypes = State::Instance().activeFgOutput == FGOutput::XeFG &&
                                   InputCommon::active_output() == LowLatencyMode::AntiLag2;
            if ((fgIsActive || xefgTypes) && pDevice != nullptr &&
                pDevice->QueryInterface(IID_PPV_ARGS(&fgPresentQueue)) == S_OK)
            {
                fgFrameMultiplier = fgIsActive ? fg->GetInterpolatedFrameCount() + 1 : 1;
            }
        }
        else
            dlssgPresentNotification = true;
    }

    // Deferred feature work (e.g. the FSR-RR denoiser dispatch recorded into
    // its own command list at evaluate) must execute after every title
    // submission of this frame and before the next frame's list, which is
    // exactly this point: the title has submitted all its command lists and
    // the swapchain has not been presented yet.
    if (auto* feature = State::Instance().currentFeature)
        feature->SubmitDeferredCommandLists();

    // This can be an inner Streamline Present. Only observe the safety receipt:
    // applying options here could re-enter the native present lock.
    auto& state = State::Instance();
    DLSSG_Dx12* danielPresentOwner = nullptr;
    if (willPresent && fg != nullptr && fg == state.currentFG && state.activeFgOutput == FGOutput::DLSSG)
    {
        const auto finalImageChain = state.currentFGSwapchain;
        const auto finalImageSource = DlssNr::LegacyFrame::SwapchainSource(pSwapChain);
        const auto finalImageOwnerSource = DlssNr::LegacyFrame::SwapchainSource(finalImageChain);
        const bool finalImageOwned = finalImageChain &&
            (pSwapChain == finalImageChain ||
             (finalImageSource.identity && finalImageSource == finalImageOwnerSource));
        if (finalImageOwned)
            danielPresentOwner = dynamic_cast<DLSSG_Dx12*>(fg);
    }
    bool nativeForwarded = false;
    const auto forwardNative = [&]() -> HRESULT {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(pSwapChain);
        nativeForwarded = true;
        // Count native forwarding attempts, not wrapper invocations or displayed
        // frames. A Daniel safety deferral has not submitted a presentation;
        // consuming its sequence here would make retries look like new frames.
        if (willPresent)
        {
            _frameCounter++;
            state.frameCount = _frameCounter;
        }

        LOG_DEBUG("Calling original present");
        // A local deferral has no native Present and must not consume a
        // DLSSG frame-type notification. Notify only at the forwarding boundary.
        if (dlssgPresentNotification)
            InputCommon::dlssg_present(producerBoundary.ReadAndTake(
                ProducerFrameRole::Provider::Dlssg, [&]{return ProducerFrameRole::ReadSource(pSwapChain);}));
        if (fgPresentQueue != nullptr)
        {
            const auto role=producerBoundary.ReadAndTake(
                ProducerFrameRole::Provider::XeFG, [&]{return ProducerFrameRole::ReadSource(pSwapChain);});
            InputCommon::fg_output_present(fgPresentQueue, false, fgFrameMultiplier, role);
            fgPresentNotified = true;
        }
        if (pPresentParameters == nullptr)
            return pSwapChain->Present(SyncInterval, Flags);
        else
            return ((IDXGISwapChain1*) pSwapChain)->Present1(SyncInterval, Flags, pPresentParameters);
    };
    // The SDK's output worker reaches this inner wrapper independently of the
    // game's outer FG Present. Retain the guide-native-use proof through the
    // actual call; a refused transition must consume neither role nor sequence.
    presentResult = danielPresentOwner ? danielPresentOwner->ForwardWithGuideSafety(forwardNative) : forwardNative();
    const bool danielPresentationDeferred = !nativeForwarded;

    DeferredRelease::Process();

    if (fgPresentQueue != nullptr)
    {
        if (fgPresentNotified)
            InputCommon::fg_output_present(fgPresentQueue, true, fgFrameMultiplier);
        fgPresentQueue->Release();
    }

    if (presentResult == S_OK)
    {
        LOG_DEBUG("Original present result: {:X}", (UINT) presentResult);
    }
    else
    {
        if (!danielPresentationDeferred)
            LOG_ERROR("Original present result: {:X}", (UINT) presentResult);

        if (presentResult == DXGI_ERROR_DEVICE_REMOVED)
        {
            if (isD3D11)
            {
                if (State::Instance().currentD3D11Device != nullptr)
                    Util::GetDeviceRemovedReason(State::Instance().currentD3D11Device);
            }
            else if (State::Instance().currentD3D12Device != nullptr)
            {
                Util::GetDeviceRemovedReason(State::Instance().currentD3D12Device);
            }
        }
    }

    return presentResult;
}

WrappedIDXGISwapChain4::WrappedIDXGISwapChain4(IDXGISwapChain* real, IUnknown* pDevice, HWND hWnd, UINT flags,
                                               bool isUWP, bool isComposition)
    : _real(real), _device(pDevice), _handle(hWnd), _refcount(1), _uwp(isUWP), _composition(isComposition)
{
    // A failed constructor has no class destructor. Keep every new reference
    // local until the whole body succeeds; the caller still owns _real on failure.
    ComPtr<IUnknown> deviceOwner(_device);
    ComPtr<IDXGISwapChain1> real1;
    ComPtr<IDXGISwapChain2> real2;
    ComPtr<IDXGISwapChain3> real3;
    ComPtr<IDXGISwapChain4> real4;
    struct RegistrationRollback
    {
        FrameLifecycle::OwnerRegistry<128>* registry = nullptr;
        std::uintptr_t native = 0, owner = 0;
        std::array<std::uintptr_t, 6> aliases {};
        bool committed = false;
        ~RegistrationRollback()
        {
            if (!registry || committed) return;
            // Remove only this facade's claim and aliases added by this body.
            // An existing provider's immutable owner remains registered.
            registry->Remove(native, owner);
            for (const auto alias : aliases)
                if (alias) registry->RemoveAlias(alias, native);
        }
    } registration;
    registration.owner = reinterpret_cast<std::uintptr_t>(this);

    ComPtr<ID3D12CommandQueue> ownerQueue;
    if (_device && SUCCEEDED(_device->QueryInterface(IID_PPV_ARGS(ownerQueue.GetAddressOf()))))
    {
        _idleQueues.Add(ownerQueue.Get());
    }
    else if (_device)
    {
        ComPtr<ID3D11Device> device11;
        _isD3D11 = SUCCEEDED(_device->QueryInterface(IID_PPV_ARGS(device11.GetAddressOf())));
    }
    _id = ++scCount;
    _lastFlags = flags;

    _real->QueryInterface(IID_PPV_ARGS(real1.GetAddressOf()));
    _real->QueryInterface(IID_PPV_ARGS(real2.GetAddressOf()));
    _real->QueryInterface(IID_PPV_ARGS(real3.GetAddressOf()));
    _real->QueryInterface(IID_PPV_ARGS(real4.GetAddressOf()));
    _real1 = real1.Get();
    _real2 = real2.Get();
    _real3 = real3.Get();
    _real4 = real4.Get();

    // The first facade owns the native chain. A wrapper created around an
    // already registered provider delegates to that same immutable owner.
    _lifecycleNative = FrameLifecycle::Dx12::Identity(_real);
    registration.native = _lifecycleNative;
    registration.registry = &FrameLifecycle::Owners();
    auto owner = FrameLifecycle::Owners().Snapshot(_lifecycleNative);
    if (!owner)
    {
        FrameLifecycle::Dx12::RegisterOwner(_real, reinterpret_cast<std::uintptr_t>(this),
                                           static_cast<std::uint32_t>(State::Instance().activeFgOutput));
        owner = FrameLifecycle::Owners().Snapshot(_lifecycleNative);
        // Claim may succeed even when the optional native alias table is full.
        _lifecycleRegistration = owner && owner->owner == reinterpret_cast<std::uintptr_t>(this);
    }
    if (owner)
    {
        _lifecycleNative = owner->native;
        _lifecycleOwner = owner->owner;
        registration.native = _lifecycleNative;
        bool aliases = true;
        std::size_t addedAliases = 0;
        for (const auto* alias : {static_cast<IUnknown*>(this), static_cast<IUnknown*>(_real),
                                 static_cast<IUnknown*>(_real1), static_cast<IUnknown*>(_real2),
                                 static_cast<IUnknown*>(_real3), static_cast<IUnknown*>(_real4)})
            if (alias)
            {
                const auto key = reinterpret_cast<std::uintptr_t>(alias);
                const bool known = FrameLifecycle::Owners().Snapshot(key).has_value();
                const bool added = FrameLifecycle::Owners().AddAlias(key, _lifecycleNative);
                if (added && !known) registration.aliases[addedAliases++] = key;
                aliases = added && aliases;
            }
        if (!aliases) _lifecycleOwner = 0;
    }
    if (!_lifecycleOwner) LOG_ERROR("Swapchain lifecycle owner could not be registered; admission disabled");

    // Hook discovery needs this class's vtable, but does not own the game's
    // renderer, HDR state, menu, or submission hooks.


    DlssNr::LegacyFrame::CreatedColor(_real);
    CheckForHdrOutput();

    LOG_INFO("{} created, real: {:X}", _id, (UINT64) real);

    // Enable proxies only when ECL can unwrap them, including submissions BEFORE the first Evaluate.
    // ArmCreate at HookToDevice keeps ProxyWrap off so Streamline/device boot stays unwrapped.
    if (DlssNr::Backend::SubmissionHooksWanted() && DlssNr::Submission::Hooks::IsArmed() &&
        !DlssNr::Submission::Hooks::ProxyWrapEnabled())
    {
        ComPtr<ID3D12CommandQueue> queue;
        const bool ready =
            pDevice && SUCCEEDED(pDevice->QueryInterface(IID_PPV_ARGS(queue.GetAddressOf()))) &&
            DlssNr::AmdBridge::EnsureSubmissionHook(queue.Get());
        DlssNr::Submission::Hooks::SetProxyWrap(ready);
        LOG_INFO("lmxxf ProxyWrap after swapchain {}: {} (early game lists wrapped: {})", _id, ready,
                 DlssNr::Submission::Hooks::g_earlyWrappedLists.load(std::memory_order_relaxed));
    }

    deviceOwner.Detach();
    real1.Detach();
    real2.Detach();
    real3.Detach();
    real4.Detach();
    registration.committed = true;
}



WrappedIDXGISwapChain4::~WrappedIDXGISwapChain4()
{
    if (_lifecycleRegistration)
        FrameLifecycle::Owners().Remove(_lifecycleNative, reinterpret_cast<std::uintptr_t>(this));
    else
        FrameLifecycle::Owners().RemoveAlias(reinterpret_cast<std::uintptr_t>(this), _lifecycleNative);
    if (_device) _device->Release();
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::QueryInterface(REFIID riid, void** ppvObject)
{
    if (!ppvObject)
        return E_POINTER;
    *ppvObject = nullptr;

    LOG_TRACE("Caller: {}", Util::WhoIsTheCaller(_ReturnAddress()));

    if (riid == __uuidof(IDXGISwapChain))
    {
        AddRef();
        *ppvObject = (IDXGISwapChain*) this;
        return S_OK;
    }
    else if (riid == __uuidof(IDXGISwapChain1))
    {
        if (_real1)
        {
            AddRef();
            *ppvObject = (IDXGISwapChain1*) this;
            return S_OK;
        }
        else
        {
            return E_NOINTERFACE;
        }
    }
    else if (riid == __uuidof(IDXGISwapChain2))
    {
        if (_real2)
        {
            AddRef();
            *ppvObject = (IDXGISwapChain2*) this;
            return S_OK;
        }
        else
        {
            return E_NOINTERFACE;
        }
    }
    else if (riid == __uuidof(IDXGISwapChain3))
    {
        if (_real3)
        {
            AddRef();
            *ppvObject = (IDXGISwapChain3*) this;
            return S_OK;
        }
        else
        {
            return E_NOINTERFACE;
        }
    }
    else if (riid == __uuidof(IDXGISwapChain4))
    {
        if (_real4)
        {
            AddRef();
            *ppvObject = (IDXGISwapChain4*) this;
            return S_OK;
        }
        else
        {
            return E_NOINTERFACE;
        }
    }
    else if (riid == __uuidof(WrappedIDXGISwapChain4))
    {
        AddRef();
        *ppvObject = this;
        return S_OK;
    }
    else if (riid == __uuidof(IUnknown))
    {
        AddRef();
        *ppvObject = (IUnknown*) this;
        return S_OK;
    }
    else if (riid == __uuidof(IDXGIObject))
    {
        AddRef();
        *ppvObject = (IDXGIObject*) this;
        return S_OK;
    }
    else if (riid == __uuidof(IDXGIDeviceSubObject))
    {
        AddRef();
        *ppvObject = (IDXGIDeviceSubObject*) this;
        return S_OK;
    }
    else if (XeFGInputs::IsXeFGSwapChainIID(riid))
    {
        // Only checked for, never called
        AddRef();
        *ppvObject = this;
        return S_OK;
    }

    *ppvObject = nullptr;
    return E_NOINTERFACE;
}

ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::AddRef()
{
    InterlockedIncrement(&_refcount);
    LOG_TRACE("Count: {}, caller: {}", _refcount, Util::WhoIsTheCaller(_ReturnAddress()));
    return _refcount;
}

ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::Release()
{
    const ULONG ret = InterlockedDecrement(&_refcount);
    if (ret != 0) return ret;
    // A deferred native release still owns GPU memory, but no longer owns a
    // game-facing generation. Other aliases must not admit work during cleanup.
    if (_lifecycleRegistration)
        FrameLifecycle::Owners().Retire(_lifecycleNative, reinterpret_cast<std::uintptr_t>(this));
    else
        FrameLifecycle::Owners().RemoveAlias(reinterpret_cast<std::uintptr_t>(this), _lifecycleNative);
    {
#ifdef USE_LOCAL_MUTEX
        OwnedLockGuard lock(_localMutex, 999);
#endif
        // Keep the original logical generation across deferred cleanup retries.
        // A later generation at the same native address is not this owner's work.
        if (!_nrCaptured)
        {
            _nrAtRetirement = DlssNr::LegacyFrame::SwapchainSource(_real);
            _nrCaptured = true;
        }
        const HRESULT menuCapture = _menuCaptured ? S_OK :
            MenuOverlayDx::CaptureRenderTargetGeneration(_real, _menuAtRetirement);
        if (SUCCEEDED(menuCapture)) _menuCaptured = true;
        if (!_retired)
        {
            auto fg = State::Instance().currentFG;
            if (State::Instance().currentWrappedSwapchain == this && fg && fg->Hwnd() == _handle)
            {
                _fgAtRetirement = State::Instance().currentFGSwapchain;
                if (auto* queue = fg->GetCommandQueue())
                {
                    _idleQueues.Add(queue);
                    _isD3D11 = false;
                }
            }
        }
        // Borrowed discovery pointers must never keep exposing a retiring wrapper.
        if (State::Instance().currentSwapchain == this) State::Instance().currentSwapchain = nullptr;
        if (State::Instance().currentRealSwapchain == this || State::Instance().currentRealSwapchain == _real) State::Instance().currentRealSwapchain = nullptr;
        if (State::Instance().currentWrappedSwapchain == this) State::Instance().currentWrappedSwapchain = nullptr;

        const auto idle = WaitForGPUIdle();
        const auto cleanup = FAILED(menuCapture) ? menuCapture :
            SUCCEEDED(idle) ? MenuOverlayDx::CleanupRenderTargetGeneration(_menuAtRetirement) : idle;
        if (FAILED(cleanup))
        {
            LOG_ERROR("Retaining swapchain until owned queue/menu cleanup succeeds: {:X}", (UINT) cleanup);
            _retired = true;
            // Transfer one internal reference to the retirement callback. Removed/unknown
            // completion remains retained; a shutdown-dropped callback deliberately retains it.
            InterlockedIncrement(&_refcount);
            DeferredRelease::EnqueueWhen([this] { return SUCCEEDED(WaitForGPUIdle(0)); }, [this] { Release(); });
            return 0;
        }

        auto fg = State::Instance().currentFG;
        if (!Config::Instance()->FGPreserveSwapChain.value_or_default() && fg != nullptr &&
            _fgAtRetirement != nullptr && State::Instance().currentFGSwapchain == _fgAtRetirement &&
            fg->Hwnd() == _handle && fg->Mutex.getOwner() != 1 && fg->SwapchainContext() != nullptr)
        {
            fg->Deactivate();
            if (!fg->ReleaseSwapchain(_handle))
            {
                _retired = true;
                InterlockedIncrement(&_refcount);
                DeferredRelease::EnqueueWhen([this] { return SUCCEEDED(WaitForGPUIdle(0)); }, [this] { Release(); });
                return 0;
            }
            if (State::Instance().currentFGSwapchain == _fgAtRetirement)
                State::Instance().currentFGSwapchain = nullptr;
            if (State::Instance().currentSwapchain == _fgAtRetirement)
                State::Instance().currentSwapchain = nullptr;
        }
        SAFE_RELEASE(_real4);
        SAFE_RELEASE(_real3);
        SAFE_RELEASE(_real2);
        SAFE_RELEASE(_real1);
        {
            using namespace Lemmylevni::Diagnostics::Stage103;
            NativeScope timing(Kind::SwapchainRelease, "WrappedSwapchain.NativeRelease",
                               reinterpret_cast<std::uintptr_t>(_real), Domain::ComRefcount);
            // Copy identity before Release: a zero return can destroy the COM object.
            const auto remaining = _real->Release(); // exactly the transferred creation reference
            timing.Returned(remaining, true);
        }
    } // OwnedLockGuard must unlock the live member before destruction.
    // Cleanup acknowledged this exact source. Do not hold the wrapper mutex while
    // taking the NR work lock, and never read the native object after its Release.
    if (_nrAtRetirement.identity && _nrAtRetirement.generation)
        AmdPresentExperimental::RetireSource(_nrAtRetirement);
    delete this;
    return 0;
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetPrivateData(REFGUID Name, UINT DataSize, const void* pData)
{
    return _real->SetPrivateData(Name, DataSize, pData);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetPrivateDataInterface(REFGUID Name, const IUnknown* pUnknown)
{
    return _real->SetPrivateDataInterface(Name, pUnknown);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetPrivateData(REFGUID Name, UINT* pDataSize, void* pData)
{
    return _real->GetPrivateData(Name, pDataSize, pData);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetParent(REFIID riid, void** ppParent)
{
    return _real->GetParent(riid, ppParent);
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetDevice(REFIID riid, void** ppDevice)
{
    return _real->GetDevice(riid, ppDevice);
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::Present(UINT SyncInterval, UINT Flags)
{

    return PresentImpl(SyncInterval, Flags);
}

HRESULT WrappedIDXGISwapChain4::PresentImpl(UINT SyncInterval, UINT Flags)
{
    if (_real == nullptr)
        return DXGI_ERROR_DEVICE_REMOVED;
    const auto expected = FrameLifecycle::Dx12::OwnerOf(_real);
    if (!expected || expected->owner != _lifecycleOwner || expected->retired || _retired)
        return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto* held = FrameLifecycle::Dx12::OwnerScopes::Find(expected->native, expected->owner);
    if (held && !held->nativeForward) return DXGI_ERROR_WAS_STILL_DRAWING;
    if (expected->maintenance && (!held || held->kind != FrameLifecycle::Dx12::OwnerScopes::Kind::Maintenance))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (held && held->kind == FrameLifecycle::Dx12::OwnerScopes::Kind::Maintenance)
    {
        FrameLifecycle::Dx12::PresentScope continuation(_real, _lifecycleOwner);
        if (!continuation || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(_real, true);
        return _real->Present(SyncInterval, Flags);
    }
#ifdef USE_LOCAL_MUTEX
    // The original native call may pump a window callback into this same
    // facade. A forwarding grant is for another layer, not a recursive lock.
    if (_localMutex.isOwnedByCurrentThread()) return DXGI_ERROR_WAS_STILL_DRAWING;
#endif

    // Before the lock: a present from the game's thread must not wait for this one's spacing.
    MenuOverlayDx::SpaceFrameGenerationPresent(Flags);

#ifdef USE_LOCAL_MUTEX
    // Preserve nonblocking semantics at our own lock boundary as well as DXGI's.
    std::optional<OwnedLockGuard> blockingLock;
    std::optional<OwnedTryLockGuard> nonblockingLock;
    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0)
    {
        nonblockingLock.emplace(_localMutex, 4);
        if (!static_cast<bool>(*nonblockingLock))
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else
        blockingLock.emplace(_localMutex, 4);
#endif

    // Spacing owns no native presentation. Reserve the owner only after the
    // local mutex has serialized blocking calls; otherwise a paced SDK worker
    // rejects the application's real frame before either reaches DXGI.
    FrameLifecycle::Dx12::PresentScope lifecyclePresent(_real, _lifecycleOwner);
    if (!lifecyclePresent || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto admitted = FrameLifecycle::Dx12::OwnerOf(_real);
    if (!admitted || admitted->retired || admitted->native != expected->native ||
        admitted->owner != expected->owner || admitted->session != expected->session ||
        admitted->generation != expected->generation)
        return DXGI_ERROR_WAS_STILL_DRAWING;

    if (_composition && !IsCompositionWindow(_handle))
        _handle = FindCompositionWindow();
    if (_composition && _handle == nullptr)
    {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(_real);
        return _real->Present(SyncInterval, Flags);
    }

    HRESULT result;

    if ((Flags & DXGI_PRESENT_TEST) == 0)
    {
        DanielSwapchainInterop::RetryPending(_real);
        result = LocalPresent(_real, SyncInterval, Flags, nullptr, _device, _handle, _uwp, _real);

        // When Reflex can't be used to limit, sleep in present
        // DXVK's DXGI presents through Vulkan where the limiter already sleeps
        if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) == 0 && !State::Instance().reflexLimitsFps &&
            State::Instance().activeFgOutput == FGOutput::NoFG &&
            !IdentifyGpu::getPrimaryGpu().dxgiIsDxvk && !InputCommon::can_limit_fps())
            FrameLimit::sleep(false);
    }
    else
    {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(_real);
        result = _real->Present(SyncInterval, Flags);
    }

    return result;
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetBuffer(UINT Buffer, REFIID riid, void** ppSurface)
{
    auto result = _real->GetBuffer(Buffer, riid, ppSurface);
    return result;
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetFullscreenState(BOOL Fullscreen, IDXGIOutput* pTarget)
{
    FrameLifecycle::Dx12::MaintenanceScope lifecycleMode(_real, _lifecycleOwner,
        State::Instance().activeFgNvngx != FGNvngxReplacement::None);
    if (!lifecycleMode || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
    LOG_DEBUG("Fullscreen: {}, pTarget: {:X}, Caller: {}", Fullscreen, (size_t) pTarget,
              Util::WhoIsTheCaller(_ReturnAddress()));

    HRESULT result = S_OK;

    bool ffxLock = false;
    // Release the exact provider acquired here, even if a callback selects another.
    decltype(State::Instance().currentFG) fullscreenFG = nullptr;

    {
#ifdef USE_LOCAL_MUTEX
        // Only the acquiring thread may borrow its Present/Present1 lock.
        // Keep the existing local barrier scope: native DXGI can reenter via window messages.
        if (!(_localMutex.isOwnedByCurrentThread() &&
              (_localMutex.getOwner() == 4 || _localMutex.getOwner() == 5) &&
              State::Instance().activeFgNvngx != FGNvngxReplacement::None))
        {
            OwnedLockGuard lock(_localMutex, 3);
        }
#endif
        fullscreenFG = State::Instance().currentFG;
        if (Config::Instance()->FGUseMutexForSwapchain.value_or_default())
        {

            if (fullscreenFG != nullptr && fullscreenFG->IsActive() &&
                !(fullscreenFG->Mutex.isOwnedByCurrentThread() && fullscreenFG->Mutex.getOwner() == 3))
            {
                LOG_TRACE("Waiting ffxMutex 3, current: {}", fullscreenFG->Mutex.getOwner());
                fullscreenFG->Mutex.lock(3);
                ffxLock = true;
                LOG_TRACE("Accuired ffxMutex: {}", fullscreenFG->Mutex.getOwner());
            }
            else
            {
                LOG_TRACE("Skipping ffxMutex: no active provider or same-thread mode transaction");
            }
        }

        State::Instance().realExclusiveFullscreen = Fullscreen;

        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(_real);
        result = _real->SetFullscreenState(Fullscreen, pTarget);

        if (result != S_OK)
            LOG_ERROR("result: {:X}", (UINT) result);
        else
            LOG_DEBUG("result: {:X}", result);
    }

    if (ffxLock)
    {
        LOG_TRACE("Releasing ffxMutex: {}", fullscreenFG->Mutex.getOwner());
        fullscreenFG->Mutex.unlockThis(3);
    }

    return result;
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetFullscreenState(BOOL* pFullscreen, IDXGIOutput** ppTarget)
{
    return _real->GetFullscreenState(pFullscreen, ppTarget);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetDesc(DXGI_SWAP_CHAIN_DESC* pDesc) { return _real->GetDesc(pDesc); }

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers(UINT BufferCount, UINT Width, UINT Height,
                                                                DXGI_FORMAT NewFormat, UINT SwapChainFlags)
{
    FrameLifecycle::Dx12::MaintenanceScope lifecycleResize(_real, _lifecycleOwner,
        State::Instance().activeFgNvngx != FGNvngxReplacement::None);
    if (!lifecycleResize || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
    LOG_DEBUG("");

#ifdef USE_LOCAL_MUTEX
    // A DLSSG callback may borrow this thread's Present/Present1 lock, never a foreign owner.
    std::unique_ptr<OwnedLockGuard> resizeLock;
    if (!(_localMutex.isOwnedByCurrentThread() &&
          (_localMutex.getOwner() == 4 || _localMutex.getOwner() == 5) &&
          State::Instance().activeFgNvngx != FGNvngxReplacement::None))
        resizeLock = std::make_unique<OwnedLockGuard>(_localMutex, 1);
#endif

    const auto idleResult = WaitForGPUIdle();
    if (FAILED(idleResult)) return idleResult;
    if (!native::motion_debug::BeforeNativeResize103(_real)) return DXGI_ERROR_WAS_STILL_DRAWING;

    const HRESULT menuPrepared = MenuOverlayDx::PrepareRenderTargetCleanup(true);
    if (FAILED(menuPrepared))
        return menuPrepared;

    auto resizeFG = State::Instance().currentFG;
    const bool resizeFGLocked = resizeFG != nullptr &&
                                Config::Instance()->FGUseMutexForSwapchain.value_or_default() &&
                                !(resizeFG->Mutex.isOwnedByCurrentThread() && resizeFG->Mutex.getOwner() == 3);
    if (resizeFGLocked)
    {
        LOG_TRACE("Waiting ffxMutex 3, current: {}", resizeFG->Mutex.getOwner());
        resizeFG->Mutex.lock(3);
        LOG_TRACE("Accuired ffxMutex: {}", resizeFG->Mutex.getOwner());
    }

    HRESULT result;
    DXGI_SWAP_CHAIN_DESC desc {};
    _real->GetDesc(&desc);

    if (Config::Instance()->IsFGEnabled())
    {
        State::Instance().fgResetCapturedResources = true;
        State::Instance().fgOnlyUseCapturedResources = false;
        State::Instance().fgChanged = true;
    }

    const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(true, _handle);
    if (FAILED(menuCleanup))
    {
        if (resizeFGLocked)
            resizeFG->Mutex.unlockThis(3);
        return menuCleanup;
    }

    State::Instance().scChanged = true;

    if (!_composition && Config::Instance()->OverrideVsync.value_or_default() &&
        !State::Instance().SCExclusiveFullscreen && State::Instance().currentFG == nullptr)
    {
        LOG_DEBUG("Overriding flags");
        SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;

        if (BufferCount < 2)
            BufferCount = 2;
    }

    State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) > 0;

    LOG_DEBUG("BufferCount: {0}, Width: {1}, Height: {2}, NewFormat: {3}, SwapChainFlags: {4:X}", BufferCount, Width,
              Height, (UINT) NewFormat, SwapChainFlags);



#ifdef DXGI_DEBUG_ENABLED
    ReportDXGILiveObjects();

#ifdef ENABLE_DEBUG_LAYER_DX12
    ReportD3D12LiveObjects(State::Instance().currentD3D12Device);
#endif
#endif

    if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
    {
        ScopedSkipHeapCapture skipHeapCapture {};
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(_real);

        _lastFlags = SwapChainFlags;
        result = _real->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags);
    }
    else
    {
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(_real);
        _lastFlags = SwapChainFlags;
        result = _real->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags);
    }

    if (SUCCEEDED(result)) { lifecycleResize.Renew(); DlssNr::LegacyFrame::ResizeColor(_real); }
    // Game recreates its views before the next present, resource tracking filters them by swapchain size
    if (result == S_OK && _real->GetDesc(&State::Instance().currentSwapchainDesc) != S_OK)
        LOG_WARN("Can't get swapchain desc!");

    if (result == DXGI_ERROR_DEVICE_REMOVED && State::Instance().currentD3D12Device != nullptr)
        Util::GetDeviceRemovedReason(State::Instance().currentD3D12Device);

#ifdef DXGI_DEBUG_ENABLED
    if (result != S_OK)
        ReadDxgiInfoQueue();
#endif

    if (result == S_OK && State::Instance().currentFeature == nullptr)
    {
        State::Instance().screenWidth = static_cast<float>(Width);
        State::Instance().screenHeight = static_cast<float>(Height);
        State::Instance().lastMipBias = 100.0f;
        State::Instance().lastMipBiasMax = -100.0f;
    }

    // Crude implementation of EndlesslyFlowering's AutoHDR-ReShade
    // https://github.com/EndlesslyFlowering/AutoHDR-ReShade
    if (Config::Instance()->ForceHDR.value_or_default())
    {
        LOG_INFO("Force HDR on");

        do
        {
            if (_real3 == nullptr)
                break;

            NewFormat = DXGI_FORMAT_R16G16B16A16_FLOAT;
            DXGI_COLOR_SPACE_TYPE hdrCS = DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709;

            if (Config::Instance()->UseHDR10.value_or_default())
            {
                NewFormat = DXGI_FORMAT_R10G10B10A2_UNORM;
                hdrCS = DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020;
            }

            if (!Config::Instance()->SkipColorSpace.value_or_default())
            {
                UINT css = 0;

                result = _real3->CheckColorSpaceSupport(hdrCS, &css);

                if (result != S_OK)
                {
                    LOG_ERROR("CheckColorSpaceSupport error: {:X}", (UINT) result);
                    break;
                }

                if (DXGI_SWAP_CHAIN_COLOR_SPACE_SUPPORT_FLAG_PRESENT & css)
                {
                    result = _real3->SetColorSpace1(hdrCS);
                    if (SUCCEEDED(result))
                        DlssNr::LegacyFrame::ChangedColor(_real, hdrCS);

                    if (result != S_OK)
                    {
                        LOG_ERROR("SetColorSpace1 error: {:X}", (UINT) result);
                        break;
                    }
                }

                LOG_INFO("HDR format and color space are set");
            }

        } while (false);
    }

    State::Instance().scBuffers.clear();
    UINT bc = BufferCount;
    if (bc == 0 && _real1 != nullptr)
    {
        DXGI_SWAP_CHAIN_DESC1 desc {};

        if (_real1->GetDesc1(&desc) == S_OK)
            bc = desc.BufferCount;
    }

    for (UINT i = 0; i < bc; i++)
    {
        IUnknown* buffer;

        if (_real->GetBuffer(i, IID_PPV_ARGS(&buffer)) == S_OK)
        {
            State::Instance().scBuffers.push_back(buffer);
            buffer->Release();
        }
    }

    LOG_DEBUG("result: {0:X}", (UINT) result);

    if (resizeFGLocked)
    {
        LOG_TRACE("Releasing ffxMutex: {}", resizeFG->Mutex.getOwner());
        resizeFG->Mutex.unlockThis(3);
    }

    CheckForHdrOutput();

    return result;
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeTarget(const DXGI_MODE_DESC* pNewTargetParameters)
{
    return _real->ResizeTarget(pNewTargetParameters);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetContainingOutput(IDXGIOutput** ppOutput)
{
    return _real->GetContainingOutput(ppOutput);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetFrameStatistics(DXGI_FRAME_STATISTICS* pStats)
{
    return _real->GetFrameStatistics(pStats);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetLastPresentCount(UINT* pLastPresentCount)
{
    return _real->GetLastPresentCount(pLastPresentCount);
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetDesc1(DXGI_SWAP_CHAIN_DESC1* pDesc)
{
    return _real1->GetDesc1(pDesc);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetFullscreenDesc(DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pDesc)
{
    return _real1->GetFullscreenDesc(pDesc);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetHwnd(HWND* pHwnd) { return _real1->GetHwnd(pHwnd); }

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetCoreWindow(REFIID refiid, void** ppUnk)
{
    return _real1->GetCoreWindow(refiid, ppUnk);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::Present1(UINT SyncInterval, UINT Flags,
                                                           const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{

    return Present1Impl(SyncInterval, Flags, pPresentParameters);
}

HRESULT WrappedIDXGISwapChain4::Present1Impl(UINT SyncInterval, UINT Flags,
                                           const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{
    if (_real1 == nullptr)
        return DXGI_ERROR_DEVICE_REMOVED;
    const auto expected = FrameLifecycle::Dx12::OwnerOf(_real);
    if (!expected || expected->owner != _lifecycleOwner || expected->retired || _retired)
        return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto* held = FrameLifecycle::Dx12::OwnerScopes::Find(expected->native, expected->owner);
    if (held && !held->nativeForward) return DXGI_ERROR_WAS_STILL_DRAWING;
    if (expected->maintenance && (!held || held->kind != FrameLifecycle::Dx12::OwnerScopes::Kind::Maintenance))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (held && held->kind == FrameLifecycle::Dx12::OwnerScopes::Kind::Maintenance)
    {
        FrameLifecycle::Dx12::PresentScope continuation(_real, _lifecycleOwner);
        if (!continuation || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(_real, true);
        return _real1->Present1(SyncInterval, Flags, pPresentParameters);
    }
#ifdef USE_LOCAL_MUTEX
    if (_localMutex.isOwnedByCurrentThread()) return DXGI_ERROR_WAS_STILL_DRAWING;
#endif

    MenuOverlayDx::SpaceFrameGenerationPresent(Flags);

#ifdef USE_LOCAL_MUTEX
    // Preserve nonblocking semantics at our own lock boundary as well as DXGI's.
    std::optional<OwnedLockGuard> blockingLock;
    std::optional<OwnedTryLockGuard> nonblockingLock;
    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0)
    {
        nonblockingLock.emplace(_localMutex, 5);
        if (!static_cast<bool>(*nonblockingLock))
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else
        blockingLock.emplace(_localMutex, 5);
#endif

    // A worker may wait for spacing or the native mutex while resize/retirement
    // changes this owner. Admit after both waits and reject a changed generation.
    FrameLifecycle::Dx12::PresentScope lifecyclePresent(_real, _lifecycleOwner);
    if (!lifecyclePresent || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto admitted = FrameLifecycle::Dx12::OwnerOf(_real);
    if (!admitted || admitted->retired || admitted->native != expected->native ||
        admitted->owner != expected->owner || admitted->session != expected->session ||
        admitted->generation != expected->generation)
        return DXGI_ERROR_WAS_STILL_DRAWING;

    if (_composition && !IsCompositionWindow(_handle))
        _handle = FindCompositionWindow();
    if (_composition && _handle == nullptr)
    {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(_real);
        return _real1->Present1(SyncInterval, Flags, pPresentParameters);
    }

    HRESULT result;

    if ((Flags & DXGI_PRESENT_TEST) == 0)
    {
        DanielSwapchainInterop::RetryPending(_real);
        result = LocalPresent(_real1, SyncInterval, Flags, pPresentParameters, _device, _handle, _uwp, _real);

        // When Reflex can't be used to limit, sleep in present
        // DXVK's DXGI presents through Vulkan where the limiter already sleeps
        if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) == 0 && !State::Instance().reflexLimitsFps &&
            State::Instance().activeFgOutput == FGOutput::NoFG &&
            !IdentifyGpu::getPrimaryGpu().dxgiIsDxvk && !InputCommon::can_limit_fps())
            FrameLimit::sleep(false);
    }
    else
    {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(_real);
        result = _real1->Present1(SyncInterval, Flags, pPresentParameters);
    }

    return result;
}

BOOL STDMETHODCALLTYPE WrappedIDXGISwapChain4::IsTemporaryMonoSupported(void)
{
    return _real1->IsTemporaryMonoSupported();
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetRestrictToOutput(IDXGIOutput** ppRestrictToOutput)
{
    return _real1->GetRestrictToOutput(ppRestrictToOutput);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetBackgroundColor(const DXGI_RGBA* pColor)
{
    return _real1->SetBackgroundColor(pColor);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetBackgroundColor(DXGI_RGBA* pColor)
{
    return _real1->GetBackgroundColor(pColor);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetRotation(DXGI_MODE_ROTATION Rotation)
{
    return _real1->SetRotation(Rotation);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetRotation(DXGI_MODE_ROTATION* pRotation)
{
    return _real1->GetRotation(pRotation);
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetSourceSize(UINT Width, UINT Height)
{
    return _real2->SetSourceSize(Width, Height);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetSourceSize(UINT* pWidth, UINT* pHeight)
{
    return _real2->GetSourceSize(pWidth, pHeight);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetMaximumFrameLatency(UINT MaxLatency)
{
    return _real2->SetMaximumFrameLatency(MaxLatency);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetMaximumFrameLatency(UINT* pMaxLatency)
{
    return _real2->GetMaximumFrameLatency(pMaxLatency);
}

HANDLE STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetFrameLatencyWaitableObject(void)
{
    return _real2->GetFrameLatencyWaitableObject();
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetMatrixTransform(const DXGI_MATRIX_3X2_F* pMatrix)
{
    return _real2->SetMatrixTransform(pMatrix);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetMatrixTransform(DXGI_MATRIX_3X2_F* pMatrix)
{
    return _real2->GetMatrixTransform(pMatrix);
}

UINT STDMETHODCALLTYPE WrappedIDXGISwapChain4::GetCurrentBackBufferIndex(void)
{
    auto index = _real3->GetCurrentBackBufferIndex();
    // LOG_TRACE("index: {}", index);
    return index;
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::CheckColorSpaceSupport(DXGI_COLOR_SPACE_TYPE ColorSpace,
                                                                         UINT* pColorSpaceSupport)
{
    return _real3->CheckColorSpaceSupport(ColorSpace, pColorSpaceSupport);
}

// What one unit of the buffer means, which is the question the white point is really asking.
//
// Two of these encodings are absolute. PQ (ST.2084) puts 1.0 at 10,000 nits by definition, and
// scRGB -- linear, Rec.709 primaries -- puts 1.0 at 80 nits. In either the divisor this pass
// wants is arithmetic rather than a guess or a reading: paper white in nits over the unit. The
// rest are relative and say nothing about scale.
//
// Logged rather than used, for now. Whether a game that reports one of these actually honours it
// is the thing worth knowing before anything is built on it.
static void LogSwapchainColourSpaceScale(DXGI_COLOR_SPACE_TYPE ColorSpace)
{
    const char* meaning = "relative -- no scale to be had";
    const char* name = "other";

    switch (ColorSpace)
    {
    case DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020:
        name = "PQ / ST.2084 (HDR10)";
        meaning = "absolute: 1.0 = 10000 nits, so 203-nit paper white = 0.0203";
        break;
    case DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709:
        name = "scRGB (linear, Rec.709)";
        meaning = "absolute: 1.0 = 80 nits, so 203-nit paper white = 2.5375";
        break;
    case DXGI_COLOR_SPACE_YCBCR_FULL_GHLG_TOPLEFT_P2020:
        name = "HLG";
        break;
    case DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P2020:
        name = "Rec.2020, gamma 2.2";
        break;
    case DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709:
        name = "sRGB (SDR)";
        break;
    default:
        break;
    }

    LOG_INFO("DLSS-NR: swapchain colour space {} -- {} ({})", (int) ColorSpace, name, meaning);
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetColorSpace1(DXGI_COLOR_SPACE_TYPE ColorSpace)
{
    auto result = _real3->SetColorSpace1(ColorSpace);


    if (SUCCEEDED(result))
    {
        DlssNr::LegacyFrame::ChangedColor(_real, ColorSpace);
        UpdateOutputColorSpace(ColorSpace);

        CheckForHdrOutput();

        LOG_INFO("Output HDR Active: {}", State::Instance().hdrOutputActive);

        MenuOverlayDx::ApplyThemeStyle();

        LogSwapchainColourSpaceScale(ColorSpace);
    }
    return result;
}

HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(UINT BufferCount, UINT Width, UINT Height,
                                                                 DXGI_FORMAT Format, UINT SwapChainFlags,
                                                                 const UINT* pCreationNodeMask,
                                                                 IUnknown* const* ppPresentQueue)
{
    FrameLifecycle::Dx12::MaintenanceScope lifecycleResize(_real, _lifecycleOwner,
        State::Instance().activeFgNvngx != FGNvngxReplacement::None);
    if (!lifecycleResize || _retired) return DXGI_ERROR_WAS_STILL_DRAWING;
    LOG_DEBUG("");

#ifdef USE_LOCAL_MUTEX
    // A DLSSG callback may borrow this thread's Present/Present1 lock, never a foreign owner.
    std::unique_ptr<OwnedLockGuard> resizeLock;
    if (!(_localMutex.isOwnedByCurrentThread() &&
          (_localMutex.getOwner() == 4 || _localMutex.getOwner() == 5) &&
          State::Instance().activeFgNvngx != FGNvngxReplacement::None))
        resizeLock = std::make_unique<OwnedLockGuard>(_localMutex, 2);
#endif

    const auto idleResult = WaitForGPUIdle();
    if (FAILED(idleResult)) return idleResult;
    if (!native::motion_debug::BeforeNativeResize103(_real)) return DXGI_ERROR_WAS_STILL_DRAWING;

    const HRESULT menuPrepared = MenuOverlayDx::PrepareRenderTargetCleanup(true);
    if (FAILED(menuPrepared))
        return menuPrepared;

    QueueIdleSet nextQueues;
    if (ppPresentQueue)
    {
        DXGI_SWAP_CHAIN_DESC previous {};
        const auto descResult = _real->GetDesc(&previous);
        if (FAILED(descResult)) return descResult;
        const auto capture = nextQueues.Capture(BufferCount ? BufferCount : previous.BufferCount, ppPresentQueue);
        if (FAILED(capture)) return capture;
    }

    auto resizeFG = State::Instance().currentFG;
    const bool resizeFGLocked = resizeFG != nullptr &&
                                State::Instance().activeFgOutput == FGOutput::FSRFG &&
                                Config::Instance()->FGUseMutexForSwapchain.value_or_default() &&
                                !(resizeFG->Mutex.isOwnedByCurrentThread() && resizeFG->Mutex.getOwner() == 3);
    if (resizeFGLocked)
    {
        LOG_TRACE("Waiting ffxMutex 3, current: {}", resizeFG->Mutex.getOwner());
        resizeFG->Mutex.lock(3);
        LOG_TRACE("Accuired ffxMutex: {}", resizeFG->Mutex.getOwner());
    }

    HRESULT result = E_FAIL;
    DXGI_SWAP_CHAIN_DESC desc {};
    _real->GetDesc(&desc);

    if (Config::Instance()->IsFGEnabled())
    {
        State::Instance().fgResetCapturedResources = true;
        State::Instance().fgOnlyUseCapturedResources = false;
        State::Instance().fgChanged = true;
    }

    const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(true, _handle);
    if (FAILED(menuCleanup))
    {
        if (resizeFGLocked)
            resizeFG->Mutex.unlockThis(3);
        return menuCleanup;
    }

    State::Instance().scChanged = true;

    if (!_composition && Config::Instance()->OverrideVsync.value_or_default() &&
        !State::Instance().SCExclusiveFullscreen && State::Instance().currentFG == nullptr)
    {
        LOG_DEBUG("Overriding flags");
        SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;

        if (BufferCount < 2)
            BufferCount = 2;
    }

    State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) > 0;

    LOG_DEBUG("BufferCount: {}, Width: {}, Height: {}, NewFormat: {}, SwapChainFlags: {:X}", BufferCount, Width, Height,
              (UINT) Format, SwapChainFlags);


    bool usedResizeBuffers = false;
    // Preserve the unwrapped-chain API workaround without resizing twice.
    const bool isUsingOptiFgFeature =
        State::Instance().activeFgOutput == FGOutput::FSRFG || State::Instance().activeFgOutput == FGOutput::XeFG;
    if (isUsingOptiFgFeature && State::Instance().currentFG != nullptr)
    {
        IDXGISwapChain* skSC = nullptr;
        if (_real->QueryInterface(IID_IUnwrappedDXGISwapChain, (void**) &skSC) == S_OK && skSC != nullptr)
        {
            skSC->Release(); // the single reference acquired by QueryInterface
            usedResizeBuffers = true;
        }
    }

    DanielSwapchainInterop::ResizeReceipt queueReceipt;
    auto resize = [&]()
    {
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(_real);
        _lastFlags = SwapChainFlags;
        return usedResizeBuffers
            ? _real3->ResizeBuffers(BufferCount, Width, Height, Format, SwapChainFlags)
            : DanielSwapchainInterop::ForwardResizeBuffers1(_real3, BufferCount, Width, Height, Format, SwapChainFlags,
                                                            pCreationNodeMask, ppPresentQueue, queueReceipt);
    };
    if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
    {
        ScopedSkipHeapCapture skipHeapCapture {};
        result = resize();
    }
    else
        result = resize();

    if (SUCCEEDED(result) && ppPresentQueue && !usedResizeBuffers && queueReceipt.Current())
    {
        // Publish without COM callbacks. Releasing the retired owners can
        // reenter resize; that newer outcome must keep its own metadata.
        auto retiredQueues = std::move(_idleQueues);
        auto* retiredDevice = _device;
        _idleQueues = std::move(nextQueues);
        _device = queueReceipt.TakeQueue(); // null for opaque/heterogeneous queues
        _isD3D11 = false;
        if (retiredDevice) retiredDevice->Release();
    }
    if (SUCCEEDED(result)) { lifecycleResize.Renew(); DlssNr::LegacyFrame::ResizeColor(_real); }
    // Game recreates its views before the next present, resource tracking filters them by swapchain size
    if (result == S_OK && _real->GetDesc(&State::Instance().currentSwapchainDesc) != S_OK)
        LOG_WARN("Can't get swapchain desc!");

    if (result == DXGI_ERROR_DEVICE_REMOVED && State::Instance().currentD3D12Device != nullptr)
        Util::GetDeviceRemovedReason(State::Instance().currentD3D12Device);

#ifdef DXGI_DEBUG_ENABLED
    if (result != S_OK)
        ReadDxgiInfoQueue();
#endif

    if (result == S_OK && State::Instance().currentFeature == nullptr)
    {
        State::Instance().screenWidth = static_cast<float>(Width);
        State::Instance().screenHeight = static_cast<float>(Height);
        State::Instance().lastMipBias = 100.0f;
        State::Instance().lastMipBiasMax = -100.0f;
    }

    // Crude implementation of EndlesslyFlowering's AutoHDR-ReShade
    // https://github.com/EndlesslyFlowering/AutoHDR-ReShade
    if (Config::Instance()->ForceHDR.value_or_default())
    {
        LOG_INFO("Force HDR on");

        do
        {
            Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
            DXGI_COLOR_SPACE_TYPE hdrCS = DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709;

            if (Config::Instance()->UseHDR10.value_or_default())
            {
                Format = DXGI_FORMAT_R10G10B10A2_UNORM;
                hdrCS = DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020;
            }

            if (!Config::Instance()->SkipColorSpace.value_or_default())
            {
                UINT css = 0;

                auto result = _real3->CheckColorSpaceSupport(hdrCS, &css);

                if (result != S_OK)
                {
                    LOG_ERROR("CheckColorSpaceSupport error: {:X}", (UINT) result);
                    break;
                }

                if (DXGI_SWAP_CHAIN_COLOR_SPACE_SUPPORT_FLAG_PRESENT & css)
                {
                    result = _real3->SetColorSpace1(hdrCS);
                    if (SUCCEEDED(result))
                        DlssNr::LegacyFrame::ChangedColor(_real, hdrCS);

                    if (result != S_OK)
                    {
                        LOG_ERROR("SetColorSpace1 error: {:X}", (UINT) result);
                        break;
                    }
                }

                LOG_INFO("HDR format and color space are set");
            }

        } while (false);
    }

    State::Instance().scBuffers.clear();
    UINT bc = BufferCount;
    if (bc == 0 && _real1 != nullptr)
    {
        DXGI_SWAP_CHAIN_DESC1 desc {};

        if (_real1->GetDesc1(&desc) == S_OK)
            bc = desc.BufferCount;
    }

    for (UINT i = 0; i < bc; i++)
    {
        IUnknown* buffer;

        if (_real->GetBuffer(i, IID_PPV_ARGS(&buffer)) == S_OK)
        {
            State::Instance().scBuffers.push_back(buffer);
            buffer->Release();
        }
    }

    LOG_DEBUG("result: {0:X}", (UINT) result);

    if (resizeFGLocked)
    {
        LOG_TRACE("Releasing ffxMutex: {}", resizeFG->Mutex.getOwner());
        resizeFG->Mutex.unlockThis(3);
    }

    CheckForHdrOutput();

    return result;
}

//
HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetHDRMetaData(DXGI_HDR_METADATA_TYPE Type, UINT Size,
                                                                 void* pMetaData)
{
    return _real4->SetHDRMetaData(Type, Size, pMetaData);
}
