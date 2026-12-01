#include "pch.h"
#include <low_latency/LegacyLatency.h>
#include "FG_Hooks.h"
#include "PresentRecursion.h"
#include <telemetry/FrameDropTrace.h>
#include <diagnostics/FrameLifecycle103.h>
#include <diagnostics/HostProgress.h>
#include <legacy_motion/native/diagnostics/NativeDebugMaintenance103.h>
#include <Config.h>

#include <framegen/ffx/FSRFG_Dx12.h>
#include <framegen/xefg/XeFG_Dx12.h>
#include <framegen/dlssg/DLSSG_Dx12.h>
#include <framegen/reprojection/Reprojection_Dx12.h>

#include <inputs/FG/FSR3_Dx12_FG.h>
#include <inputs/FG/FfxApi_Dx12_FG.h>

#include <hudfix/Hudfix_Dx12.h>
#include <resource_tracking/ResTrack_Dx12.h>

#include <misc/FrameLimit.h>
#include <misc/QueueIdle.h>
#include <misc/CheckedHookTransaction.h>
#include <framegen/HostFgSwitch.h>
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <tlhelp32.h>

#include <misc/IdentifyGpu.h>
#include <hooks/Reflex_Hooks.h>
#include <low_latency/input/input_common.h>
#include <menu/menu_overlay_dx.h>
#include <dlssnr/amd/AmdPreSr.h>
#include <dlssnr/backend/LegacyFrameSource.h>
#include <dlssnr/backend/Selector.h>
#include <with_dx12/dx11_with_dx12_sc.h>
#include <upscalers/IFeature_Dx11.h>

#include <d3d12.h>
#include <detours/detours.h>

// The active provider has one swapchain. Its creation/resize queues are owned here,
// independently of State's latest observed device/queue from other swapchains.
static std::shared_ptr<QueueIdleSet> fgIdleQueues;
static IUnknown* fgQueueOwner = nullptr; // identity only, borrowed from provider/caller
static std::uintptr_t fgQueueOwnerIdentity = 0;
static bool _forcedHdrForXeFG = false;
static HANDLE _semaphore = nullptr;

// Live rebinding patches executable instructions while SDK worker threads exist.
// Retain and enroll every observed host thread, not just the caller, so Detours
// can move instruction pointers out of replaced trampolines transactionally.
class HostHookThreads
{
    std::vector<HANDLE> threads;
    LONG error = NO_ERROR;
  public:
    explicit HostHookThreads(bool live)
    {
        if (!live) return;
        const auto snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
        if (snapshot == INVALID_HANDLE_VALUE) { error = GetLastError(); return; }
        THREADENTRY32 entry { sizeof(entry) };
        if (!Thread32First(snapshot, &entry)) error = GetLastError();
        else do {
            if (entry.th32OwnerProcessID != GetCurrentProcessId() || entry.th32ThreadID == GetCurrentThreadId()) continue;
            const auto thread = OpenThread(THREAD_SUSPEND_RESUME | THREAD_GET_CONTEXT | THREAD_SET_CONTEXT |
                                           THREAD_QUERY_INFORMATION, FALSE, entry.th32ThreadID);
            if (thread) threads.push_back(thread);
            else if (GetLastError() != ERROR_INVALID_PARAMETER) { error = GetLastError(); break; }
        } while (Thread32Next(snapshot, &entry));
        CloseHandle(snapshot);
    }
    ~HostHookThreads() { for (const auto thread : threads) CloseHandle(thread); }
    LONG Enroll()
    {
        if (error != NO_ERROR) return error;
        auto result = DetourUpdateThread(GetCurrentThread());
        for (const auto thread : threads) {
            if (result != NO_ERROR) break;
            result = DetourUpdateThread(thread);
        }
        return result;
    }
};

static std::uintptr_t FGSwapchainIdentity(IUnknown* swapchain);

static bool RegisterFGLifecycleOwner(IDXGISwapChain* swapchain)
{
    const auto canonical = FrameLifecycle::Dx12::Identity(swapchain);
    auto registered = FrameLifecycle::Owners().Snapshot(canonical);
    if (!registered)
    {
        const auto owner = State::Instance().currentFG
            ? reinterpret_cast<std::uintptr_t>(State::Instance().currentFG) : canonical;
        if (!FrameLifecycle::Dx12::RegisterOwner(swapchain, owner,
            static_cast<std::uint32_t>(State::Instance().activeFgOutput))) return false;
        registered = FrameLifecycle::Owners().Snapshot(canonical);
    }
    if (!registered) return false;
    // A wrapper may already map its IUnknown to the underlying native chain.
    // Never replace that owner/provider with the latest global configuration.
    bool aliases = FrameLifecycle::Owners().AddAlias(reinterpret_cast<std::uintptr_t>(swapchain), registered->native);
    const auto add = [&](auto* typed) {
        if (typed) aliases = FrameLifecycle::Owners().AddAlias(reinterpret_cast<std::uintptr_t>(typed), registered->native) && aliases;
    };
    Microsoft::WRL::ComPtr<IDXGISwapChain1> one;
    Microsoft::WRL::ComPtr<IDXGISwapChain2> two;
    Microsoft::WRL::ComPtr<IDXGISwapChain3> three;
    Microsoft::WRL::ComPtr<IDXGISwapChain4> four;
    swapchain->QueryInterface(IID_PPV_ARGS(&one)); add(one.Get());
    swapchain->QueryInterface(IID_PPV_ARGS(&two)); add(two.Get());
    swapchain->QueryInterface(IID_PPV_ARGS(&three)); add(three.Get());
    swapchain->QueryInterface(IID_PPV_ARGS(&four)); add(four.Get());
    return aliases;
}

enum class DlssgSourceMatch { Owner, Foreign, Unknown };

template<class Current>
static DlssgSourceMatch MatchDlssgSource(IUnknown* source, IUnknown* published, Current stillCurrent)
{
    if (source && source == published)
        return DlssgSourceMatch::Owner;
    const auto candidate = FGSwapchainIdentity(source);
    if (!stillCurrent())
        return DlssgSourceMatch::Unknown;
    const auto target = FGSwapchainIdentity(published);
    if (!candidate || !target)
        return DlssgSourceMatch::Unknown;
    return candidate == target ? DlssgSourceMatch::Owner : DlssgSourceMatch::Foreign;
}

template<class Forward>
static HRESULT ForwardDlssgDisplay(IDXGISwapChain* source, Forward forward,
                                   const GuideFormatState::NativeMask* inherited = nullptr, bool retryOff = false)
{
    auto& state = State::Instance();
    auto* owner = state.activeFgOutput == FGOutput::DLSSG ? dynamic_cast<DLSSG_Dx12*>(state.currentFG) : nullptr;
    if (!owner)
        return forward();
    auto* published = state.currentFGSwapchain;
    const auto generation = owner->streamlineInputGeneration.Get();
    // COM qualification can call back into the game. A replacement invalidates
    // this decision, including any earlier evidence of a different owner.
    const auto stillCurrent = [&] {
        return state.activeFgOutput == FGOutput::DLSSG && state.currentFG == owner &&
               state.currentFGSwapchain == published && owner->streamlineInputGeneration.Get() == generation;
    };
    const auto match = MatchDlssgSource(source, published, stillCurrent);
    if (!stillCurrent())
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (match == DlssgSourceMatch::Foreign)
        return forward();
    if (retryOff && (!owner->PrepareDanielPresentation() || !stillCurrent()))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (!inherited && state.activeFgInput == FGInput::Upscaler &&
        state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 && Util::IsDx9BridgeHost() &&
        !owner->HostGuidePresentSafe())
        return DXGI_ERROR_WAS_STILL_DRAWING;
    return owner->ForwardWithGuideSafety(forward, match == DlssgSourceMatch::Owner, inherited);
}

// A proxy can call either hook again while the outer call is still preparing,
// presenting, or querying status. Never start a second frame transaction here.
template<class Forward>
static HRESULT ForwardNestedPresent(IDXGISwapChain* source, UINT flags, Forward forward)
{
    // Mask inherited SDK grants before any COM qualification can call back.
    xefg::NativeForwardScope inherited({});
    GuideFormatState::NativeMask inheritedGuide;
    auto& state = State::Instance();
    auto* owner = state.activeFgOutput == FGOutput::XeFG ? dynamic_cast<XeFG_Dx12*>(state.currentFG) : nullptr;
    const auto entryKey = owner && source == state.currentFGSwapchain
        ? owner->SdkPresentKey(source) : xefg::NativePresentKey{};
    const auto role = entryKey ? FrameLifecycle::PresentRole::SdkTransaction : FrameLifecycle::PresentRole::Physical;
    const auto registeredOwner = entryKey
        ? FrameLifecycle::Owners().Snapshot(reinterpret_cast<std::uintptr_t>(source))
        : FrameLifecycle::Dx12::OwnerOf(source);
    std::optional<FrameLifecycle::Dx12::PresentScope> ownerScope;
    if (registeredOwner)
    {
        ownerScope.emplace(source, registeredOwner->owner, role);
        if (!static_cast<bool>(*ownerScope)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (entryKey) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto forwardNative = [&] {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(source, false, role);
        return forward(role);
    };
    if (state.activeFgOutput == FGOutput::DLSSG && !(flags & DXGI_PRESENT_TEST))
    {
        return ForwardDlssgDisplay(source, forwardNative, &inheritedGuide);
    }
    const auto qualified = owner ? owner->QualifyPresentSource(source) : XeFG_Dx12::PresentSource{};
    if (registeredOwner)
    {
        const auto admitted = FrameLifecycle::Dx12::OwnerOf(source);
        if (!admitted || admitted->retired || admitted->native != registeredOwner->native ||
            admitted->owner != registeredOwner->owner || admitted->session != registeredOwner->session ||
            admitted->generation != registeredOwner->generation)
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    if (entryKey && (owner != state.currentFG || state.activeFgOutput != FGOutput::XeFG ||
                     source != state.currentFGSwapchain || !owner->IsSdkPresentEntry(source, qualified, entryKey)))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    const bool probe = (flags & DXGI_PRESENT_TEST) != 0;
    const bool nonblocking = (flags & DXGI_PRESENT_DO_NOT_WAIT) != 0;
    const auto key = owner ? owner->NativeKey(qualified) : xefg::NativePresentKey{};
    const bool continuation = !probe && !nonblocking && inherited.Inherited(key);
    if (!owner || qualified.foreign) return forwardNative();
    if (probe)
    {
        xefg::PresentObservation::Scope observation(owner->Observation());
        return forwardNative();
    }
    xefg::GenerationAccess::Lease forwarding(owner->GenerationAccess(), xefg::GenerationAccess::Operation::Display);
    if (!forwarding || !owner->PresentSafe(continuation)) return DXGI_ERROR_WAS_STILL_DRAWING;
    xefg::PresentObservation::Scope observation(continuation ? nullptr : owner->Observation());
    xefg::NativeForwardScope native(continuation ? key : xefg::NativePresentKey{});
    if (qualified && !continuation)
        state.slFGInputs.modernSkipPresent(owner);
    return forwardNative();
}

static std::uintptr_t FGSwapchainIdentity(IUnknown* swapchain)
{
    if (!swapchain) return 0;
    Microsoft::WRL::ComPtr<IUnknown> identity;
    return swapchain->QueryInterface(IID_PPV_ARGS(&identity)) == S_OK
        ? reinterpret_cast<std::uintptr_t>(identity.Get()) : 0;
}

// The factory publishes one caller reference. Only XeFG and FSR can retire their
// retained swapchain by releasing their context. Never drain SDK or overlay refs.
namespace FGRetention
{
struct Record
{
    IDXGISwapChain* chain;
    IFGFeature_Dx12* provider;
    std::uintptr_t queueIdentity;
    std::shared_ptr<QueueIdleSet> creationQueues; // keeps the creation queue identity valid across ResizeBuffers1
    ULONG sdkRefs;
    std::atomic<bool> released { false };
    std::atomic<bool> pinned { false };

    Record(IDXGISwapChain* sc, IFGFeature_Dx12* fg, std::uintptr_t queue,
           std::shared_ptr<QueueIdleSet> queues, ULONG refs)
        : chain(sc), provider(fg), queueIdentity(queue), creationQueues(std::move(queues)), sdkRefs(refs) {}
    ~Record() { if (pinned.load()) chain->Release(); }
};

// Clear the published pointer before the last pin's COM Release re-enters this hook.
struct Registry
{
    std::atomic<std::shared_ptr<Record>> active;
    ~Registry() { active.store(nullptr); }
};
static Registry registry;

static void Publish(IDXGISwapChain* chain, ID3D12CommandQueue* queue)
{
    auto& state = State::Instance();
    registry.active.store(nullptr);
    const bool eligible = (state.activeFgOutput == FGOutput::FSRFG && dynamic_cast<FSRFG_Dx12*>(state.currentFG)) ||
                          (state.activeFgOutput == FGOutput::XeFG && dynamic_cast<XeFG_Dx12*>(state.currentFG));
    if (state.currentFGSwapchain != chain || !eligible) return;
    chain->AddRef();
    const auto refs = chain->Release();
    if (refs)
        registry.active.store(std::make_shared<Record>(chain, state.currentFG, FGSwapchainIdentity(queue), fgIdleQueues, refs - 1));
}

static std::shared_ptr<Record> ForRelease(IUnknown* chain)
{
    auto record = registry.active.load();
    if (!record || record->chain != chain) return {};
    auto& state = State::Instance();
    if (state.currentFGSwapchain != chain || state.currentFG != record->provider ||
        !Config::Instance()->FGPreserveSwapChain.value_or_default() || state.isShuttingDown)
    {
        registry.active.compare_exchange_strong(record, nullptr);
        return {};
    }
    // A provider with no native reference needs exactly one of ours. Acquire it
    // while the caller is still alive and release it with this record.
    if (!record->sdkRefs && !record->pinned.exchange(true)) chain->AddRef();
    return record;
}

// A later AddRef by an overlay does not undo the game's last Release.
static std::shared_ptr<Record> Released()
{
    auto record = registry.active.load();
    auto& state = State::Instance();
    if (record && record->chain == state.currentFGSwapchain && record->provider == state.currentFG &&
        record->released.load()) return record;
    return {};
}

// Call only after waiting the captured owner queues and entering factory admission.
static bool Retire(IDXGISwapChain* chain)
{
    auto record = Released();
    if (!record || record->chain != chain) return false;
    auto& state = State::Instance();
    auto* fg = record->provider;
    if (!fg->ReleaseSwapchain(fg->Hwnd()) || fg->SwapchainContext() != nullptr) return false;
    if (state.currentFGSwapchain == chain) state.currentFGSwapchain = nullptr;
    if (state.currentSwapchain == chain) state.currentSwapchain = nullptr;
    if (fgQueueOwner == chain)
    {
        fgQueueOwner = nullptr;
        fgQueueOwnerIdentity = 0;
        fgIdleQueues.reset();
    }
    registry.active.compare_exchange_strong(record, nullptr);
    return true;
}

static HRESULT Prepare(HWND hwnd, ID3D12CommandQueue* queue, IDXGISwapChain*& previous, bool& retained)
{
    auto record = Released();
    retained = record && record->chain == previous;
    if (!retained) return FGHooks::IsSecondWindow(hwnd) ? E_NOINTERFACE : S_OK;
    if (record->provider->Hwnd() == hwnd && record->queueIdentity &&
        record->queueIdentity == FGSwapchainIdentity(queue) && Config::Instance()->FGPreserveSwapChain.value_or_default())
        return S_OK;
    if (!Retire(previous)) return E_FAIL;
    previous = nullptr;
    retained = false;
    return S_OK;
}

static void Acquired(IDXGISwapChain* chain, ID3D12CommandQueue* queue, bool reused)
{
    if (!reused) Publish(chain, queue);
    else if (auto record = registry.active.load(); record && record->chain == chain)
        record->released.store(false);
}
}

static bool IsFGQueueOwner(IUnknown* swapchain)
{
    return swapchain && (swapchain == fgQueueOwner ||
        (fgQueueOwnerIdentity && FGSwapchainIdentity(swapchain) == fgQueueOwnerIdentity));
}

static bool IsActiveFGSwapchain(IUnknown* swapchain)
{
    auto* published = State::Instance().currentFGSwapchain;
    return published && (swapchain == published || (IsFGQueueOwner(published) && IsFGQueueOwner(swapchain)));
}

HRESULT FGHooks::WaitForFGOwner(IUnknown* swapchain, ID3D12CommandQueue* bridgeQueue)
{
    if (!fgIdleQueues || !IsFGQueueOwner(swapchain)) return E_NOINTERFACE;
    if (bridgeQueue) fgIdleQueues->Add(bridgeQueue);
    if (auto* fg = State::Instance().currentFG; fg && IsFGQueueOwner(State::Instance().currentFGSwapchain))
        if (auto* queue = fg->GetCommandQueue()) fgIdleQueues->Add(queue);
    return fgIdleQueues->Wait();
}

FGHooks::HostQueueOwnership FGHooks::CaptureHostFGQueueOwnership(IUnknown* swapchain)
{
    if (!IsActiveFGSwapchain(swapchain) || !IsFGQueueOwner(swapchain)) return {};
    return { fgIdleQueues, fgQueueOwnerIdentity };
}

struct BridgeFGCreationScope
{
    const bool acquired = Dx11wDx12SC::BeginFGCreation();
    ~BridgeFGCreationScope() { if (acquired) Dx11wDx12SC::EndFGCreation(); }
};

static bool CheckForFGStatus()
{
    // Need to check overlay menu parameter, goes to places it shouldn't go
    // if (!Config::Instance()->OverlayMenu.value_or_default())
    //    return false;

    if (State::Instance().activeFgInput == FGInput::NoFG || State::Instance().activeFgInput == FGInput::NvngxFG)
        return false;

    // Disable FG if amd dll is not found
    if (State::Instance().activeFgOutput == FGOutput::FSRFG)
    {
        FfxApiProxy::InitFfxDx12();
        if (!FfxApiProxy::IsFGReady())
        {
            ImGui::InsertNotification(
                { ImGuiToastType::Error, 20000, "Can't init FSR FG\nAre you missing the required DLLs?" });

            LOG_DEBUG("Can't init FfxApiProxy, disabling FGOutput");
            Config::Instance()->FGOutput.set_volatile_value(FGOutput::NoFG);
            State::Instance().activeFgOutput = Config::Instance()->FGOutput.value_or_default();
        }
    }
    else if (State::Instance().activeFgOutput == FGOutput::XeFG && !XeFGProxy::InitXeFG())
    {
        ImGui::InsertNotification(
            { ImGuiToastType::Error, 20000, "Can't init XeFG\nAre you missing the required DLLs?" });

        LOG_DEBUG("Can't init XeFGProxy, disabling FGOutput");
        Config::Instance()->FGOutput.set_volatile_value(FGOutput::NoFG);
        State::Instance().activeFgOutput = Config::Instance()->FGOutput.value_or_default();
    }
    else if (State::Instance().activeFgOutput == FGOutput::DLSSG && !StreamlineProxy::LoadStreamline())
    {
        // A native game DLSS-G session owns its output.
        if (!State::Instance().gameDlssgNative)
        {
            ImGui::InsertNotification(
                { ImGuiToastType::Error, 20000, "Can't init DLSSG Output\nAre you missing the streamline folder?" });
        }

        LOG_DEBUG("Can't init StreamlineProxy, disabling FGOutput");
        Config::Instance()->FGOutput.set_volatile_value(FGOutput::NoFG);
        State::Instance().activeFgOutput = Config::Instance()->FGOutput.value_or_default();

        Config::Instance()->FGNvngxReplacement.set_volatile_value(FGNvngxReplacement::None);
        State::Instance().activeFgNvngx = Config::Instance()->FGNvngxReplacement.value_or_default();
    }

    if (State::Instance().activeFgOutput == FGOutput::NoFG)
    {
        LOG_WARN("FGOutput doesn't have any FG active");
        return false;
    }

    return true;
}

bool FGHooks::IsSecondWindow(HWND hWnd)
{
    return State::Instance().currentFGSwapchain != nullptr && _hwnd != nullptr && hWnd != nullptr && hWnd != _hwnd &&
           IsWindow(_hwnd) && IsWindowVisible(_hwnd);
}

bool FGHooks::RtssLoaded()
{
    // RTSS can be started or closed while the game runs, so look again every couple of seconds.
    static std::atomic<ULONGLONG> checked = 0;
    static std::atomic<bool> loaded = false;
    const auto now = GetTickCount64();
    if (now - checked > 2000)
    {
        checked = now;
        loaded = GetModuleHandleW(L"RTSSHooks64.dll") != nullptr || GetModuleHandleW(L"RTSSHooks.dll") != nullptr;
    }
    return loaded;
}

HRESULT FGHooks::CreateSwapChain(IDXGIFactory* pFactory, IUnknown* pDevice, DXGI_SWAP_CHAIN_DESC* pDesc,
                                 IDXGISwapChain** ppSwapChain)
{
    BridgeFGCreationScope bridgeRetirement;
    if (!bridgeRetirement.acquired) return DXGI_ERROR_WAS_STILL_DRAWING;
    if (IsSecondWindow(pDesc->OutputWindow) && !FGRetention::Released())
    {
        LOG_INFO("Swapchain for another window ({:X}) while the game's FG swapchain is up, created without FG",
                 (size_t) pDesc->OutputWindow);
        return E_NOINTERFACE;
    }

    if (auto* fg = State::Instance().currentFG;
        fg && !fg->CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (!CheckForFGStatus())
    {
        LOG_WARN("Can't init FG Feature or invalid FGOutput setting!");
        return E_NOINTERFACE;
    }

    // Check if it's Dx12
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> cq;
    if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) != S_OK)
    {
        LOG_ERROR("FG Feature requires D3D12 Command Queue!");
        return E_INVALIDARG;
    }

    auto* previousSwapchain = State::Instance().currentFGSwapchain;
    if (previousSwapchain)
    {
        const auto idle = WaitForFGOwner(State::Instance().currentFGSwapchain);
        if (FAILED(idle)) return idle;
    }
    auto nextQueues = std::make_shared<QueueIdleSet>();
    nextQueues->Add(cq.Get());

    if (State::Instance().currentFG == nullptr)
    {
        // FG Init
        if (State::Instance().activeFgOutput == FGOutput::FSRFG)
        {
            State::Instance().currentFG = new FSRFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::XeFG)
        {
            State::Instance().currentFG = new XeFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::DLSSG)
        {
            State::Instance().currentFG = new DLSSG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::Reprojection)
        {
            State::Instance().currentFG = new Reprojection_Dx12();
        }
    }

    bool retained = false;
    const auto prepared = FGRetention::Prepare(pDesc->OutputWindow, cq.Get(), previousSwapchain, retained);
    if (FAILED(prepared)) return prepared;
    bool reuseSwapchain = previousSwapchain && State::Instance().currentFG->Hwnd() == pDesc->OutputWindow &&
                          Config::Instance()->FGPreserveSwapChain.value_or_default();
    if (previousSwapchain && !reuseSwapchain)
    {
        // The provider's convenience Create method discards this boolean. Gate
        // replacement explicitly so failed retirement cannot become new creation.
        if (!State::Instance().currentFG->ReleaseSwapchain(State::Instance().currentFG->Hwnd())) return E_FAIL;
        if (State::Instance().currentFGSwapchain == previousSwapchain)
            State::Instance().currentFGSwapchain = nullptr;
        if (State::Instance().currentSwapchain == previousSwapchain)
            State::Instance().currentSwapchain = nullptr;
    }

    // Create FG swapchain
    auto fg = State::Instance().currentFG;
    bool scResult = false;

    {
        ScopedSkipDxgiLoadChecks skipDxgiLoadChecks {};

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = true;

        if (State::Instance().activeFgOutput == FGOutput::XeFG && !pDesc->Windowed)
            LOG_WARN("Using exclusive fullscreen with XeFG!!!");

        // These effects are not supported in DX12
        if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_SEQUENTIAL)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_SEQUENTIAL is not supported in DX12, changing to FLIP_SEQUENTIAL");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
        }
        else if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_DISCARD)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_DISCARD is not supported in DX12, changing to FLIP_DISCARD");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        }

        const auto create = [&] { return fg->CreateSwapchain(pFactory, cq.Get(), pDesc, ppSwapChain, true); };
        scResult = create();
        if (!scResult && retained && SUCCEEDED(WaitForFGOwner(previousSwapchain)) && FGRetention::Retire(previousSwapchain))
        {
            reuseSwapchain = false;
            scResult = create();
        }

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = false;
    }

    if (scResult)
    {
        // The lower CreateSwapchain method already transferred one caller reference.
        if (!reuseSwapchain)
        {
            fgIdleQueues = std::move(nextQueues);
            fgQueueOwner = *ppSwapChain;
            fgQueueOwnerIdentity = FGSwapchainIdentity(fgQueueOwner);
        }
        SetFGSwapchain(*ppSwapChain, pDesc->OutputWindow);
        FGRetention::Acquired(*ppSwapChain, cq.Get(), reuseSwapchain);

        return S_OK;
    }

    return E_INVALIDARG;
}

HRESULT FGHooks::CreateSwapChainForHwnd(IDXGIFactory* pFactory, IUnknown* pDevice, HWND hWnd,
                                        DXGI_SWAP_CHAIN_DESC1* pDesc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                        IDXGIOutput* pRestrictToOutput, IDXGISwapChain1** ppSwapChain)
{
    BridgeFGCreationScope bridgeRetirement;
    if (!bridgeRetirement.acquired) return DXGI_ERROR_WAS_STILL_DRAWING;
    if (IsSecondWindow(hWnd) && !FGRetention::Released())
    {
        LOG_INFO("Swapchain for another window ({:X}) while the game's FG swapchain is up, created without FG",
                 (size_t) hWnd);
        return E_NOINTERFACE;
    }

    if (auto* fg = State::Instance().currentFG;
        fg && !fg->CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    if (!CheckForFGStatus())
    {
        LOG_WARN("Can't init FG Feature or invalid FGOutput setting!");
        return E_NOINTERFACE;
    }

    // Check if it's Dx12
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> cq;
    if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) != S_OK)
    {
        LOG_ERROR("FG Feature requires D3D12 Command Queue!");
        return E_INVALIDARG;
    }

    auto* previousSwapchain = State::Instance().currentFGSwapchain;
    if (previousSwapchain)
    {
        const auto idle = WaitForFGOwner(State::Instance().currentFGSwapchain);
        if (FAILED(idle)) return idle;
    }
    auto nextQueues = std::make_shared<QueueIdleSet>();
    nextQueues->Add(cq.Get());

    if (State::Instance().currentFG == nullptr)
    {
        // FG Init
        if (State::Instance().activeFgOutput == FGOutput::FSRFG)
        {
            State::Instance().currentFG = new FSRFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::XeFG)
        {
            State::Instance().currentFG = new XeFG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::DLSSG)
        {
            State::Instance().currentFG = new DLSSG_Dx12();
        }
        else if (State::Instance().activeFgOutput == FGOutput::Reprojection)
        {
            State::Instance().currentFG = new Reprojection_Dx12();
        }
    }

    bool retained = false;
    const auto prepared = FGRetention::Prepare(hWnd, cq.Get(), previousSwapchain, retained);
    if (FAILED(prepared)) return prepared;
    bool reuseSwapchain = previousSwapchain && State::Instance().currentFG->Hwnd() == hWnd &&
                          Config::Instance()->FGPreserveSwapChain.value_or_default();
    if (previousSwapchain && !reuseSwapchain)
    {
        // The provider's convenience Create method discards this boolean. Gate
        // replacement explicitly so failed retirement cannot become new creation.
        if (!State::Instance().currentFG->ReleaseSwapchain(State::Instance().currentFG->Hwnd())) return E_FAIL;
        if (State::Instance().currentFGSwapchain == previousSwapchain)
            State::Instance().currentFGSwapchain = nullptr;
        if (State::Instance().currentSwapchain == previousSwapchain)
            State::Instance().currentSwapchain = nullptr;
    }

    // Create FG swapchain
    auto fg = State::Instance().currentFG;
    bool scResult = false;

    {
        ScopedSkipDxgiLoadChecks skipDxgiLoadChecks {};

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = true;

        if (State::Instance().activeFgOutput == FGOutput::XeFG && pFullscreenDesc != nullptr &&
            !pFullscreenDesc->Windowed)
            LOG_WARN("Using exclusive fullscreen with XeFG!!!");

        // These effects are not supported in DX12
        if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_SEQUENTIAL)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_SEQUENTIAL is not supported in DX12, changing to FLIP_SEQUENTIAL");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
        }
        else if (pDesc->SwapEffect == DXGI_SWAP_EFFECT_DISCARD)
        {
            LOG_WARN("DXGI_SWAP_EFFECT_DISCARD is not supported in DX12, changing to FLIP_DISCARD");
            pDesc->SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        }

        const auto create = [&] { return fg->CreateSwapchain1(pFactory, cq.Get(), hWnd, pDesc, pFullscreenDesc, ppSwapChain, true); };
        scResult = create();
        if (!scResult && retained && SUCCEEDED(WaitForFGOwner(previousSwapchain)) && FGRetention::Retire(previousSwapchain))
        {
            reuseSwapchain = false;
            scResult = create();
        }

        if (Config::Instance()->FGDontUseSwapchainBuffers.value_or_default())
            State::Instance().skipHeapCapture = false;
    }

    if (scResult)
    {
        // The lower CreateSwapchain method already transferred one caller reference.
        if (!reuseSwapchain)
        {
            fgIdleQueues = std::move(nextQueues);
            fgQueueOwner = *ppSwapChain;
            fgQueueOwnerIdentity = FGSwapchainIdentity(fgQueueOwner);
        }
        SetFGSwapchain((IDXGISwapChain*) *ppSwapChain, hWnd);
        FGRetention::Acquired(*ppSwapChain, cq.Get(), reuseSwapchain);

        return S_OK;
    }

    return E_INVALIDARG;
}

void FGHooks::SetFGSwapchain(IDXGISwapChain* pSwapChain, HWND hWnd)
{
    if (pSwapChain == nullptr)
        return;
    if (!RegisterFGLifecycleOwner(pSwapChain))
    {
        LOG_ERROR("FG swapchain lifecycle registration failed");
        return;
    }

    _hwnd = hWnd;

    if (_dx12InteropPresentSC == pSwapChain)
    {
        _dx12InteropPresentSC = nullptr;
        _dx12InteropPresentHwnd = nullptr;
    }

    DlssNr::LegacyFrame::CreatedColor(pSwapChain);
    State::Instance().currentFGSwapchain = pSwapChain;
    State::Instance().currentSwapchain = pSwapChain;

    HookFGSwapchain(pSwapChain);
}

void FGHooks::SetDx12InteropPresentSC(IDXGISwapChain* pSwapChain, HWND hWnd)
{
    if (pSwapChain == nullptr)
        return;
    if (!RegisterFGLifecycleOwner(pSwapChain))
    {
        LOG_ERROR("Interop swapchain lifecycle registration failed");
        return;
    }

    _dx12InteropPresentSC = pSwapChain;
    _dx12InteropPresentHwnd = hWnd;

    LOG_INFO("Set DX12 presenting swapchain: {:X}, hWnd: {:X}", (size_t) pSwapChain, (size_t) hWnd);
}

void FGHooks::ClearDx12InteropPresentSC(IUnknown* pSwapChain)
{
    if (pSwapChain == nullptr || pSwapChain != _dx12InteropPresentSC)
        return;

    LOG_INFO("Clearing DX12 presenting swapchain: {:X}", (size_t) pSwapChain);

    _dx12InteropPresentSC = nullptr;
    _dx12InteropPresentHwnd = nullptr;
}

bool FGHooks::IsDx12InteropPresentSC(IUnknown* pSwapChain)
{
    return pSwapChain != nullptr && pSwapChain == _dx12InteropPresentSC;
}

void FGHooks::HookFGSwapchain(IDXGISwapChain* pSwapChain)
{
    if (o_FGSCPresent != nullptr || pSwapChain == nullptr)
        return;

    void** pFactoryVTable = *reinterpret_cast<void***>(pSwapChain);

    o_FGRelease = (PFN_Release) pFactoryVTable[2];
    o_FGSCPresent = (PFN_Present) pFactoryVTable[8];
    o_FGSCSetFullscreenState = (PFN_SetFullscreenState) pFactoryVTable[10];
    o_FGSCGetFullscreenState = (PFN_GetFullscreenState) pFactoryVTable[11];
    o_FGSCResizeBuffers = (PFN_ResizeBuffers) pFactoryVTable[13];
    o_FGSCResizeTarget = (PFN_ResizeTarget) pFactoryVTable[14];
    o_FGSCGetFullscreenDesc = (PFN_GetFullscreenDesc) pFactoryVTable[19];
    o_FGSCPresent1 = (PFN_Present1) pFactoryVTable[22];
    o_FGSCGetFrameLatencyWaitableObject = (PFN_GetFrameLatencyWaitableObject) pFactoryVTable[33];
    o_FGSCResizeBuffers1 = (PFN_ResizeBuffers1) pFactoryVTable[39];

    if (o_FGSCPresent != nullptr)
    {
        LOG_INFO("Hooking FG SwapChain present");
        LOG_TRACE("FGRelease: {:X}", (size_t) o_FGRelease);
        LOG_TRACE("FGSCPresent: {:X}", (size_t) o_FGSCPresent);
        LOG_TRACE("FGSCSetFullscreenState: {:X}", (size_t) o_FGSCSetFullscreenState);
        LOG_TRACE("FGSCGetFullscreenState: {:X}", (size_t) o_FGSCGetFullscreenState);
        LOG_TRACE("FGSCResizeBuffers: {:X}", (size_t) o_FGSCResizeBuffers);
        LOG_TRACE("FGSCResizeTarget: {:X}", (size_t) o_FGSCResizeTarget);
        LOG_TRACE("FGSCGetFullscreenDesc: {:X}", (size_t) o_FGSCGetFullscreenDesc);
        LOG_TRACE("FGSCPresent1: {:X}", (size_t) o_FGSCPresent1);
        LOG_TRACE("FGSCResizeBuffers1: {:X}", (size_t) o_FGSCResizeBuffers1);
        LOG_TRACE("FGSCGetFrameLatencyWaitableObject: {:X}", (size_t) o_FGSCGetFrameLatencyWaitableObject);

        HostHookThreads threads(HostFgSwitch::Control.Available());
        LONG detourResult = DetourTransactionBegin();
        const bool transactionOpen = detourResult == NO_ERROR;
        if (transactionOpen) detourResult = threads.Enroll();
        const auto attach = [&](PVOID* original, PVOID hook) {
            if (detourResult == NO_ERROR) detourResult = DetourAttach(original, hook);
        };

        attach((PVOID*)&o_FGRelease, (PVOID)hkFGRelease);
        attach((PVOID*)&o_FGSCPresent, (PVOID)hkFGPresent);
        attach((PVOID*)&o_FGSCResizeTarget, (PVOID)hkResizeTarget);
        attach((PVOID*)&o_FGSCResizeBuffers, (PVOID)hkResizeBuffers);
        attach((PVOID*)&o_FGSCSetFullscreenState, (PVOID)hkSetFullscreenState);

        if (o_FGSCPresent1 != nullptr)
            attach((PVOID*)&o_FGSCPresent1, (PVOID)hkFGPresent1);

        if (o_FGSCResizeBuffers1 != nullptr)
            attach((PVOID*)&o_FGSCResizeBuffers1, (PVOID)hkResizeBuffers1);

        if (State::Instance().activeFgOutput == FGOutput::XeFG)
        {
            if (o_FGSCGetFullscreenState != nullptr)
                attach((PVOID*)&o_FGSCGetFullscreenState, (PVOID)hkGetFullscreenState);

            if (o_FGSCGetFullscreenDesc != nullptr)
                attach((PVOID*)&o_FGSCGetFullscreenDesc, (PVOID)hkGetFullscreenDesc);

            if ((Config::Instance()->SimulateWaitableObject.value_or_default() ||
                 (State::Instance().gameEngine == GameEngineType::Unity &&
                  State::Instance().activeFgOutput == FGOutput::XeFG)) &&
                o_FGSCGetFrameLatencyWaitableObject != nullptr)
            {
                attach((PVOID*)&o_FGSCGetFrameLatencyWaitableObject, (PVOID)hkGetFrameLatencyWaitableObject);
            }
        }

        if (detourResult == NO_ERROR) detourResult = DetourTransactionCommit();
        else if (transactionOpen) DetourTransactionAbort();
        if (detourResult == NO_ERROR)
        {
            _hookedXeFGExtras = State::Instance().activeFgOutput == FGOutput::XeFG;
            _hookedWaitable = _hookedXeFGExtras && o_FGSCGetFrameLatencyWaitableObject &&
                (Config::Instance()->SimulateWaitableObject.value_or_default() || State::Instance().gameEngine == GameEngineType::Unity);
        }
        if (detourResult != NO_ERROR)
        {
            LOG_ERROR("Failed to attach detour: {:X}", detourResult);
            o_FGRelease = nullptr;
            o_FGSCPresent = nullptr;
            o_FGSCSetFullscreenState = nullptr;
            o_FGSCGetFullscreenState = nullptr;
            o_FGSCResizeBuffers = nullptr;
            o_FGSCResizeTarget = nullptr;
            o_FGSCGetFullscreenDesc = nullptr;
            o_FGSCPresent1 = nullptr;
            o_FGSCResizeBuffers1 = nullptr;
            o_FGSCGetFrameLatencyWaitableObject = nullptr;
        }
    }
}

bool FGHooks::ResetHostFGHooks(IDXGISwapChain* retiring, HostQueueOwnership& detached)
{
    if (o_FGSCPresent)
    {
        // The caller has stopped the host producer, disabled generation and fenced
        // its queues. Native output callbacks are held at the presentation barrier.
        HostHookThreads threads(true);
        const auto result = HookSafety::CheckedTransaction(
            [] { return DetourTransactionBegin(); },
            [&] { return threads.Enroll(); },
            [] {
                LONG error = NO_ERROR;
                const auto detach = [&](PVOID* original, PVOID hook) {
                    if (error == NO_ERROR && *original) error = DetourDetach(original, hook);
                };
                detach((PVOID*)&o_FGRelease, (PVOID)hkFGRelease);
                detach((PVOID*)&o_FGSCPresent, (PVOID)hkFGPresent);
                detach((PVOID*)&o_FGSCResizeTarget, (PVOID)hkResizeTarget);
                detach((PVOID*)&o_FGSCResizeBuffers, (PVOID)hkResizeBuffers);
                detach((PVOID*)&o_FGSCSetFullscreenState, (PVOID)hkSetFullscreenState);
                detach((PVOID*)&o_FGSCPresent1, (PVOID)hkFGPresent1);
                detach((PVOID*)&o_FGSCResizeBuffers1, (PVOID)hkResizeBuffers1);
                if (_hookedXeFGExtras) {
                    detach((PVOID*)&o_FGSCGetFullscreenState, (PVOID)hkGetFullscreenState);
                    detach((PVOID*)&o_FGSCGetFullscreenDesc, (PVOID)hkGetFullscreenDesc);
                }
                if (_hookedWaitable) detach((PVOID*)&o_FGSCGetFrameLatencyWaitableObject, (PVOID)hkGetFrameLatencyWaitableObject);
                return error;
            }, [] { return DetourTransactionCommit(); }, [] { DetourTransactionAbort(); });
        if (result != NO_ERROR) {
            LOG_ERROR("Host FG hook retirement failed: {:X}; old bindings retained", result);
            return false;
        }
    }
    o_FGRelease = nullptr; o_FGSCPresent = nullptr; o_FGSCPresent1 = nullptr;
    o_FGSCResizeTarget = nullptr; o_FGSCResizeBuffers = nullptr; o_FGSCResizeBuffers1 = nullptr;
    o_FGSCSetFullscreenState = nullptr; o_FGSCGetFullscreenState = nullptr; o_FGSCGetFullscreenDesc = nullptr;
    o_FGSCGetFrameLatencyWaitableObject = nullptr;
    _hookedXeFGExtras = _hookedWaitable = false;
    _skipResize = _skipResize1 = false; _lastFGFrameTime = -1.0;
    detached.swapchainIdentity = IsFGQueueOwner(retiring) ? fgQueueOwnerIdentity : 0;
    detached.queues = std::move(fgIdleQueues);
    detached.retention = FGRetention::registry.active.exchange(nullptr);
    if (detached.retention && detached.retention->pinned.exchange(false))
        detached.retention->chain->Release();
    fgQueueOwner = nullptr;
    fgQueueOwnerIdentity = 0;
    return true;
}

bool FGHooks::RestoreHostFGSwapchain(IDXGISwapChain* swapchain, HWND hwnd, HostQueueOwnership& detached)
{
    if (!detached.queues || !detached.swapchainIdentity || HasFGHooks() ||
        FGSwapchainIdentity(swapchain) != detached.swapchainIdentity)
        return false;

    HookFGSwapchain(swapchain);
    if (!HasFGHooks()) return false;

    fgQueueOwner = swapchain;
    fgQueueOwnerIdentity = detached.swapchainIdentity;
    // The host still needs the same queue owners if provider reactivation fails.
    fgIdleQueues = detached.queues;
    detached.swapchainIdentity = 0;
    SetFGSwapchain(swapchain, hwnd);
    if (auto saved = std::move(detached.retention))
        FGRetention::registry.active.store(std::make_shared<FGRetention::Record>(
            swapchain, saved->provider, saved->queueIdentity, saved->creationQueues, saved->sdkRefs));
    return true;
}

HRESULT FGHooks::hkSetFullscreenState(IDXGISwapChain* This, BOOL Fullscreen, IDXGIOutput* pTarget)
{
    const auto lifecycleOwner = FrameLifecycle::Dx12::OwnerOf(This);
    std::optional<FrameLifecycle::Dx12::MaintenanceScope> lifecycleMode;
    if (lifecycleOwner)
    {
        lifecycleMode.emplace(This, lifecycleOwner->owner,
            State::Instance().activeFgNvngx != FGNvngxReplacement::None);
        if (!static_cast<bool>(*lifecycleMode)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (IsActiveFGSwapchain(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
    FrameLifecycle::Dx12::ResizeForwardScope modeForward(This);
    IFGFeature* fg = State::Instance().currentFG;

    if (fg != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    bool modeChanged = false;
    bool orgFS = Fullscreen;
    if (Config::Instance()->FGXeFGForceBorderless.value_or_default())
    {
        if (Fullscreen)
        {
            Fullscreen = false;

            if (!State::Instance().SCExclusiveFullscreen)
            {
                State::Instance().SCExclusiveFullscreen = true;
                modeChanged = true;
            }

            LOG_DEBUG("Prevented exclusive fullscreen");
        }
        else
        {
            if (State::Instance().SCExclusiveFullscreen)
            {
                modeChanged = true;
                State::Instance().SCExclusiveFullscreen = false;
            }
        }
    }

    State::Instance().realExclusiveFullscreen = Fullscreen;

    if (State::Instance().activeFgOutput == FGOutput::XeFG && Fullscreen)
        LOG_WARN("Using exclusive fullscreen with XeFG!!!");

    auto result = S_OK;

    if (!Config::Instance()->FGXeFGForceBorderless.value_or_default())
    {
        result = o_FGSCSetFullscreenState(This, Fullscreen, pTarget);
        LOG_DEBUG("Fullscreen: {}, pTarget: {:X}, Result: {:X}", Fullscreen, (size_t) pTarget, (UINT) result);
    }

    if (result == S_OK && modeChanged)
    {
        LOG_DEBUG("Mode changed");

        DXGI_SWAP_CHAIN_DESC scDesc {};
        This->GetDesc(&scDesc);

        if (State::Instance().SCExclusiveFullscreen)
        {
            SetWindowLongPtr(_hwnd, GWL_STYLE, WS_POPUP | WS_VISIBLE);
            SetWindowLongPtr(_hwnd, GWL_EXSTYLE, WS_EX_APPWINDOW);

            Util::MonitorInfo info;

            if (pTarget != nullptr)
                info = Util::GetMonitorInfoForOutput(pTarget);
            else
                info = Util::GetMonitorInfoForWindow(_hwnd);

            LOG_DEBUG("Overriding window size: {}x{}, and pos: {}x{} at monitor: {}", info.width, info.height, info.x,
                      info.y, wstring_to_string(info.name));

            SetWindowPos(_hwnd, HWND_TOP, info.x, info.y, info.width, info.height, SWP_FRAMECHANGED | SWP_SHOWWINDOW);
        }
        else
        {
            SetWindowLongPtr(_hwnd, GWL_STYLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE);
            SetWindowLongPtr(_hwnd, GWL_EXSTYLE, WS_EX_OVERLAPPEDWINDOW);
            SetWindowPos(_hwnd, nullptr, 0, 0, scDesc.BufferDesc.Width, scDesc.BufferDesc.Height,
                         SWP_FRAMECHANGED | SWP_NOZORDER | SWP_NOACTIVATE);
        }
    }

    return result;
}

HANDLE FGHooks::hkGetFrameLatencyWaitableObject(IDXGISwapChain2* This)
{
    if (State::Instance().activeFgOutput != FGOutput::XeFG)
        return o_FGSCGetFrameLatencyWaitableObject(This);

    if (_semaphore == nullptr)
    {
        _semaphore = CreateSemaphore(nullptr, 16, 16, nullptr);

        if (_semaphore == nullptr)
            return nullptr;
    }

    HANDLE duplicatedHandle = nullptr;

    if (!DuplicateHandle(GetCurrentProcess(), _semaphore, GetCurrentProcess(), &duplicatedHandle, 0, FALSE,
                         DUPLICATE_SAME_ACCESS))
    {
        return nullptr;
    }

    return duplicatedHandle;
}

HRESULT FGHooks::hkGetFullscreenDesc(IDXGISwapChain1* This, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pDesc)
{
    auto result = o_FGSCGetFullscreenDesc(This, pDesc);

    if (result == S_OK && State::Instance().SCExclusiveFullscreen &&
        Config::Instance()->FGXeFGForceBorderless.value_or_default())
    {
        pDesc->Windowed = false;
    }

    return result;
}

HRESULT FGHooks::hkGetFullscreenState(IDXGISwapChain* This, BOOL* pFullscreen, IDXGIOutput** ppTarget)
{
    auto result = o_FGSCGetFullscreenState(This, pFullscreen, ppTarget);

    if (result == S_OK && State::Instance().SCExclusiveFullscreen &&
        Config::Instance()->FGXeFGForceBorderless.value_or_default())
    {
        *pFullscreen = true;
    }

    return result;
}

struct ResizeScope
{
    inline static thread_local unsigned depth = 0;
    std::optional<OwnedLockGuard> lock;

    ResizeScope(IFGFeature_Dx12* fg, uint32_t owner)
    {
        if (depth++ == 0 && fg && Config::Instance()->FGUseMutexForSwapchain.value_or_default() &&
            !fg->Mutex.isOwnedByCurrentThread() && !(fg->Mutex.getOwner() == 7 && InSendMessage()))
            lock.emplace(fg->Mutex, owner);
    }
    ~ResizeScope() { lock.reset(); --depth; }
};

HRESULT FGHooks::hkResizeBuffers(IDXGISwapChain* This, UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT NewFormat,
                                 UINT SwapChainFlags)
{
    const auto lifecycleOwner = FrameLifecycle::Dx12::OwnerOf(This);
    std::optional<FrameLifecycle::Dx12::MaintenanceScope> lifecycleResize;
    if (lifecycleOwner)
    {
        lifecycleResize.emplace(This, lifecycleOwner->owner,
            State::Instance().activeFgNvngx != FGNvngxReplacement::None);
        if (!static_cast<bool>(*lifecycleResize)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (IsActiveFGSwapchain(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto forwardResize = [&]() {
        if (!native::motion_debug::BeforeNativeResize103(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(This);
        const auto nativeResult = o_FGSCResizeBuffers(This, BufferCount, Width, Height, NewFormat, SwapChainFlags);
        if (SUCCEEDED(nativeResult) && lifecycleResize)
        { lifecycleResize->Renew(); DlssNr::LegacyFrame::ResizeColor(This); }
        return nativeResult;
    };
    Util::InvalidateDisplayCadence();
    InputCommon::reset_tv_cadence();
    // Only this chain and this thread may consume a synchronous internal-call grant.
    if (!IsActiveFGSwapchain(This)) return forwardResize();
    // Skip XeFG's internal call
    if (_skipResize)
    {
        LOG_DEBUG("XeFG call skipping");
        _skipResize = false;

        IDXGISwapChain* sc = nullptr;

        if (sc != nullptr)
        {
            auto result = sc->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags);
            LOG_DEBUG("XeFG internal ResizeBuffers result: {:X}", (UINT) result);
            return result;
        }

        return forwardResize();
    }

    const auto idleResult = WaitForFGOwner(This);
    if (FAILED(idleResult)) return idleResult;

    if (State::Instance().activeFgOutput == FGOutput::XeFG)
    {
        if (Config::Instance()->FGXeFGForceBorderless.value_or_default())
        {
            SwapChainFlags &= ~DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH;
        }

        if (State::Instance().SCLastFlags != SwapChainFlags)
        {
            LOG_WARN("SwapChainFlags changed from {:X} to {:X}", State::Instance().SCLastFlags, SwapChainFlags);

            if (State::Instance().activeFgOutput == FGOutput::XeFG)
            {
                LOG_WARN("Preventing flag change for XeFG!");
                SwapChainFlags = State::Instance().SCLastFlags;
            }
        }
    }

    // DLSSG creates its swapchain with ALLOW_TEARING and DXGI rejects resizes that add or remove it
    if (State::Instance().activeFgOutput == FGOutput::DLSSG && !(SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING))
    {
        LOG_DEBUG("Keeping DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING for DLSSG");
        SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    LOG_DEBUG("BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}", BufferCount, Width, Height,
              (UINT) NewFormat, SwapChainFlags);

    auto fgDx12 = State::Instance().currentFG;
    IFGFeature* fg = fgDx12;

    if (!State::Instance().SCExclusiveFullscreen && Config::Instance()->FGSkipResizeBuffers.value_or_default())
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (This->GetDesc(&desc) == S_OK)
        {
            LOG_DEBUG("SC BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}", desc.BufferCount,
                      desc.BufferDesc.Width, desc.BufferDesc.Height, (UINT) desc.BufferDesc.Format,
                      State::Instance().SCLastFlags);

            if (BufferCount == 0)
                BufferCount = desc.BufferCount;

            if ((desc.BufferDesc.Width == Width || Width == 0) && (desc.BufferDesc.Height == Height || Height == 0) &&
                (NewFormat == desc.BufferDesc.Format || NewFormat == 0) &&
                State::Instance().SCLastFlags == SwapChainFlags &&
                (BufferCount == desc.BufferCount || BufferCount == 0))
            {
                LOG_DEBUG("Skipping resize");

                if (Config::Instance()->FGModifyBufferState.value_or_default() ||
                    Config::Instance()->FGModifySCIndex.value_or_default())
                {
                    auto swapchain = ((IDXGISwapChain3*) This);
                    auto swapchainIndex = swapchain->GetCurrentBackBufferIndex();

                    if (fgDx12 != nullptr && Config::Instance()->FGModifyBufferState.value_or_default())
                    {
                        LOG_INFO("Trying to change backbuffer state to COMMON");

                        auto cmdList = fgDx12->GetUICommandList();

                        if (cmdList != nullptr)
                        {
                            for (size_t i = 0; i < desc.BufferCount; i++)
                            {
                                ID3D12Resource* backBuffer = nullptr;
                                if (swapchain->GetBuffer(swapchainIndex, IID_PPV_ARGS(&backBuffer)) == S_OK)
                                {
                                    auto barrier = CD3DX12_RESOURCE_BARRIER::Transition(
                                        backBuffer, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COMMON);

                                    cmdList->ResourceBarrier(1, &barrier);

                                    backBuffer->Release();
                                }
                            }
                        }
                    }

                    if (swapchainIndex != 0 && Config ::Instance()->FGModifySCIndex.value_or_default())
                    {
                        auto presents = desc.BufferCount - swapchainIndex;

                        LOG_DEBUG("Trying to reset backbuffer index: {} with {} present calls", swapchainIndex,
                                  presents);

                        FrameLifecycle::Dx12::NativeForwardScope maintenanceForward(This, true);
                        for (size_t i = 0; i < presents; i++)
                        {
                            swapchain->Present(0, 0);
                        }
                    }
                }

                return S_OK;
            }
        }

        // Docs say you cannot do that
        // SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) > 0;

    State::Instance().SCLastFlags = SwapChainFlags;

    ResizeScope resizeScope(fgDx12, 6677);
    if (fg != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    _skipResize1 = true;


    HRESULT result;
    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
        result = forwardResize();
    }

    _skipResize1 = false;

    LOG_DEBUG("Result: {:X}, Caller: {}", (UINT) result, Util::WhoIsTheCaller(_ReturnAddress()));

    if (result == S_OK)
    {
        if (fg != nullptr)
        {
            State::Instance().fgChanged = true;
            fg->Deactivate();
            fg->UpdateTarget();
        }
    }

    // Resize window to cover the screen
    if (result == S_OK && Config::Instance()->FGXeFGForceBorderless.value_or_default() &&
        State::Instance().SCExclusiveFullscreen)
    {
        SetWindowLongPtr(_hwnd, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        SetWindowLongPtr(_hwnd, GWL_EXSTYLE, WS_EX_APPWINDOW);

        Util::MonitorInfo info;
        info = Util::GetMonitorInfoForWindow(_hwnd);

        LOG_DEBUG("Overriding window size: {}x{}, and pos: {}x{} at monitor: {}", info.width, info.height, info.x,
                  info.y, wstring_to_string(info.name));

        SetWindowPos(_hwnd, HWND_TOP, info.x, info.y, info.width, info.height, SWP_FRAMECHANGED | SWP_SHOWWINDOW);
    }

    return result;
}

HRESULT FGHooks::hkResizeTarget(IDXGISwapChain* This, const DXGI_MODE_DESC* pNewTargetParameters)
{
    if (Config::Instance()->FGXeFGForceBorderless.value_or_default())
    {
        LOG_DEBUG("Skipping resize target.");
        return S_OK;
    }

    IFGFeature* fg = State::Instance().currentFG;

    if (fg != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    return o_FGSCResizeTarget(This, pNewTargetParameters);
}

HRESULT FGHooks::hkResizeBuffers1(IDXGISwapChain3* This, UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT Format,
                                  UINT SwapChainFlags, const UINT* pCreationNodeMask, IUnknown* const* ppPresentQueue)
{
    const auto lifecycleOwner = FrameLifecycle::Dx12::OwnerOf(This);
    std::optional<FrameLifecycle::Dx12::MaintenanceScope> lifecycleResize;
    if (lifecycleOwner)
    {
        lifecycleResize.emplace(This, lifecycleOwner->owner,
            State::Instance().activeFgNvngx != FGNvngxReplacement::None);
        if (!static_cast<bool>(*lifecycleResize)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (IsActiveFGSwapchain(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto forwardResize = [&]() {
        if (!native::motion_debug::BeforeNativeResize103(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
        FrameLifecycle::Dx12::ResizeForwardScope ownerForward(This);
        const auto nativeResult = o_FGSCResizeBuffers1(This, BufferCount, Width, Height, Format, SwapChainFlags,
                                                       pCreationNodeMask, ppPresentQueue);
        if (SUCCEEDED(nativeResult) && lifecycleResize)
        { lifecycleResize->Renew(); DlssNr::LegacyFrame::ResizeColor(This); }
        return nativeResult;
    };
    Util::InvalidateDisplayCadence();
    InputCommon::reset_tv_cadence();
    // Only this chain and this thread may consume a synchronous internal-call grant.
    if (!IsActiveFGSwapchain(This)) return forwardResize();
    // Skip XeFG's internal call
    if (_skipResize1)
    {
        LOG_DEBUG("XeFG call skipping");
        _skipResize1 = false;

        IDXGISwapChain3* sc = nullptr;

        if (sc != nullptr)
        {
            auto result = sc->ResizeBuffers1(BufferCount, Width, Height, Format, SwapChainFlags, pCreationNodeMask,
                                             ppPresentQueue);

            LOG_DEBUG("XeFG internal ResizeBuffers1 result: {:X}", (UINT) result);
            return result;
        }

        return forwardResize();
    }

    const auto idleResult = WaitForFGOwner(This);
    if (FAILED(idleResult)) return idleResult;
    auto nextQueues = std::make_shared<QueueIdleSet>();
    if (ppPresentQueue)
    {
        DXGI_SWAP_CHAIN_DESC previous {};
        const auto descResult = This->GetDesc(&previous);
        if (FAILED(descResult)) return descResult;
        const auto capture = nextQueues->Capture(BufferCount ? BufferCount : previous.BufferCount, ppPresentQueue);
        if (FAILED(capture)) return capture;
    }

    if (State::Instance().activeFgOutput == FGOutput::XeFG)
    {
        if (Config::Instance()->FGXeFGForceBorderless.value_or_default())
        {
            SwapChainFlags &= ~DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH;
        }

        if (State::Instance().SCLastFlags != SwapChainFlags)
        {
            LOG_WARN("SwapChainFlags changed from {:X} to {:X}", State::Instance().SCLastFlags, SwapChainFlags);

            if (State::Instance().activeFgOutput == FGOutput::XeFG)
            {
                LOG_WARN("Preventing flag change for XeFG!");
                SwapChainFlags = State::Instance().SCLastFlags;
            }
        }
    }

    // DLSSG creates its swapchain with ALLOW_TEARING and DXGI rejects resizes that add or remove it
    if (State::Instance().activeFgOutput == FGOutput::DLSSG && !(SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING))
    {
        LOG_DEBUG("Keeping DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING for DLSSG");
        SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    LOG_DEBUG("BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}, Caller: {}", BufferCount,
              Width, Height, (UINT) Format, SwapChainFlags, Util::WhoIsTheCaller(_ReturnAddress()));

    auto fgDx12 = State::Instance().currentFG;
    IFGFeature* fg = fgDx12;

    if (!ppPresentQueue && !State::Instance().SCExclusiveFullscreen &&
        Config::Instance()->FGSkipResizeBuffers.value_or_default())
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (This->GetDesc(&desc) == S_OK)
        {
            LOG_DEBUG("SC BufferCount: {}, Width: {}, Height: {}, NewFormat:{}, SwapChainFlags: {:X}", desc.BufferCount,
                      desc.BufferDesc.Width, desc.BufferDesc.Height, (UINT) desc.BufferDesc.Format,
                      State::Instance().SCLastFlags);

            if (BufferCount == 0)
                BufferCount = desc.BufferCount;

            if ((desc.BufferDesc.Width == Width || Width == 0) && (desc.BufferDesc.Height == Height || Height == 0) &&
                (Format == desc.BufferDesc.Format || Format == 0) && State::Instance().SCLastFlags == SwapChainFlags &&
                (BufferCount == desc.BufferCount || BufferCount == 0))
            {
                LOG_DEBUG("Skipping resize");

                if (Config::Instance()->FGModifyBufferState.value_or_default() ||
                    Config::Instance()->FGModifySCIndex.value_or_default())
                {
                    auto swapchain = ((IDXGISwapChain3*) This);
                    auto swapchainIndex = swapchain->GetCurrentBackBufferIndex();

                    if (fgDx12 != nullptr && Config::Instance()->FGModifyBufferState.value_or_default())
                    {
                        LOG_INFO("Trying to change backbuffer state to COMMON");

                        auto cmdList = fgDx12->GetUICommandList();
                        if (cmdList != nullptr)
                        {
                            for (size_t i = 0; i < desc.BufferCount; i++)
                            {
                                ID3D12Resource* backBuffer = nullptr;
                                if (swapchain->GetBuffer(swapchainIndex, IID_PPV_ARGS(&backBuffer)) == S_OK)
                                {
                                    auto barrier = CD3DX12_RESOURCE_BARRIER::Transition(
                                        backBuffer, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COMMON);

                                    cmdList->ResourceBarrier(1, &barrier);

                                    backBuffer->Release();
                                }
                            }
                        }
                    }

                    if (swapchainIndex != 0 && Config ::Instance()->FGModifySCIndex.value_or_default())
                    {
                        auto presents = desc.BufferCount - swapchainIndex;

                        LOG_DEBUG("Trying to reset backbuffer index: {} with {} present calls", swapchainIndex,
                                  presents);

                        FrameLifecycle::Dx12::NativeForwardScope maintenanceForward(This, true);
                        for (size_t i = 0; i < presents; i++)
                        {
                            swapchain->Present(0, 0);
                        }
                    }
                }

                return S_OK;
            }
        }

        // SwapChainFlags |= DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    }

    // Menu retirement must succeed before changing game flags or FG state.
    // Healthy calls keep their existing cleanup ordering below.
    if (Config::Instance()->OverlayMenu.value_or_default())
    {
        const HRESULT menuPrepared = MenuOverlayDx::PrepareRenderTargetCleanup(false);
        if (FAILED(menuPrepared))
            return menuPrepared;
    }

    State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) > 0;

    State::Instance().SCLastFlags = SwapChainFlags;

    ResizeScope resizeScope(fgDx12, 6678);
    if (fg != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    // Release menu render targets
    if (Config::Instance()->OverlayMenu.value_or_default())
    {
        const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(false, NULL);
        if (FAILED(menuCleanup))
            return menuCleanup;
    }


    HRESULT result;
    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
        _skipResize = true;

        result = forwardResize();

        _skipResize = false;
    }

    LOG_DEBUG("Result: {:X}, Caller: {}", (UINT) result, Util::WhoIsTheCaller(_ReturnAddress()));

    if (result == S_OK)
    {
        if (fg != nullptr)
        {
            State::Instance().fgChanged = true;
            fg->Deactivate();
            fg->UpdateTarget();
        }
    }

    // Resize window to cover the screen
    if (result == S_OK && Config::Instance()->FGXeFGForceBorderless.value_or_default() &&
        State::Instance().SCExclusiveFullscreen)
    {
        SetWindowLongPtr(_hwnd, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        SetWindowLongPtr(_hwnd, GWL_EXSTYLE, WS_EX_APPWINDOW);

        Util::MonitorInfo info;
        info = Util::GetMonitorInfoForWindow(_hwnd);

        LOG_DEBUG("Overriding window size: {}x{}, and pos: {}x{} at monitor: {}", info.width, info.height, info.x,
                  info.y, wstring_to_string(info.name));

        SetWindowPos(_hwnd, HWND_TOP, info.x, info.y, info.width, info.height, SWP_FRAMECHANGED | SWP_SHOWWINDOW);
    }

    if (SUCCEEDED(result) && ppPresentQueue)
        fgIdleQueues = std::move(nextQueues);

    return result;
}

HRESULT FGHooks::hkFGPresent(IDXGISwapChain* This, UINT SyncInterval, UINT Flags)
{
    const FGPresentRecursion::Scope call;
    if (!call.outermost)
        return ForwardNestedPresent(This, Flags, [&](FrameLifecycle::PresentRole role) {
            namespace HP=Lemmylevni::Diagnostics::HostProgress;
            return HP::OriginalPresent({HP::PresentPath::Nested,false,role==FrameLifecycle::PresentRole::SdkTransaction}, This,
                [&] { return o_FGSCPresent(This, SyncInterval, Flags); });
        });
    const auto& state=State::Instance();
    const char* provider=state.activeFgOutput==FGOutput::XeFG?"XeFG":
        state.activeFgOutput==FGOutput::DLSSG?(state.activeFgNvngx==FGNvngxReplacement::Daniel?"Daniel MFG":"DLSSG"):
        state.activeFgOutput==FGOutput::FSRFG?"FSRFG":"other";
    Lemmylevni::Diagnostics::Frame103::Call trace(reinterpret_cast<std::uintptr_t>(This),Flags & DXGI_PRESENT_TEST,provider);
    const auto result=FGPresent(This, SyncInterval, Flags, nullptr);
    trace.Finish(result);
    return result;
}

HRESULT FGHooks::hkFGPresent1(IDXGISwapChain1* This, UINT SyncInterval, UINT Flags,
                              const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{
    const FGPresentRecursion::Scope call;
    if (!call.outermost)
        return ForwardNestedPresent(This, Flags, [&](FrameLifecycle::PresentRole role) {
            namespace HP=Lemmylevni::Diagnostics::HostProgress;
            return HP::OriginalPresent({HP::PresentPath::Nested,true,role==FrameLifecycle::PresentRole::SdkTransaction}, This,
                [&] { return o_FGSCPresent1(This, SyncInterval, Flags, pPresentParameters); });
        });
    const auto& state=State::Instance();
    const char* provider=state.activeFgOutput==FGOutput::XeFG?"XeFG":
        state.activeFgOutput==FGOutput::DLSSG?(state.activeFgNvngx==FGNvngxReplacement::Daniel?"Daniel MFG":"DLSSG"):
        state.activeFgOutput==FGOutput::FSRFG?"FSRFG":"other";
    Lemmylevni::Diagnostics::Frame103::Call trace(reinterpret_cast<std::uintptr_t>(This),Flags & DXGI_PRESENT_TEST,provider);
    const auto result=FGPresent(This, SyncInterval, Flags, pPresentParameters);
    trace.Finish(result);
    return result;
}

HRESULT FGHooks::FGPresent(IDXGISwapChain* This, UINT SyncInterval, UINT Flags,
                           const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{
    auto& state = State::Instance();
    auto config = Config::Instance();

    auto* xefgOwner = state.activeFgOutput == FGOutput::XeFG ? dynamic_cast<XeFG_Dx12*>(state.currentFG) : nullptr;
    const auto xefgEntryKey = xefgOwner && This == state.currentFGSwapchain
        ? xefgOwner->SdkPresentKey(This) : xefg::NativePresentKey{};
    const bool sdkEntry = static_cast<bool>(xefgEntryKey);
    const auto lifecycleRole = sdkEntry ? FrameLifecycle::PresentRole::SdkTransaction
                                       : FrameLifecycle::PresentRole::Physical;
    const auto lifecycleOwner = sdkEntry
        ? FrameLifecycle::Owners().Snapshot(reinterpret_cast<std::uintptr_t>(This))
        : FrameLifecycle::Dx12::OwnerOf(This);
    std::optional<FrameLifecycle::Dx12::PresentScope> lifecyclePresent;
    if (lifecycleOwner)
    {
        lifecyclePresent.emplace(This, lifecycleOwner->owner, lifecycleRole);
        if (!static_cast<bool>(*lifecyclePresent)) return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    else if (IsActiveFGSwapchain(This)) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto forwardOriginal = [&]() {
        FrameLifecycle::Dx12::NativeForwardScope ownerForward(This, false, lifecycleRole);
        namespace HP=Lemmylevni::Diagnostics::HostProgress;
        return HP::OriginalPresent({HP::PresentPath::Generic,pPresentParameters!=nullptr,
            lifecycleRole==FrameLifecycle::PresentRole::SdkTransaction}, This, [&] {
            if (pPresentParameters == nullptr) return o_FGSCPresent(This, SyncInterval, Flags);
            return o_FGSCPresent1((IDXGISwapChain1*) This, SyncInterval, Flags, pPresentParameters);
        });
    };

    if (lifecyclePresent && lifecyclePresent->MaintenanceContinuation()) return forwardOriginal();

    // Probes never advance NR, source/cut history, latency or SDK observations.
    const auto xefgSource = xefgOwner ? xefgOwner->QualifyPresentSource(This) : XeFG_Dx12::PresentSource{};
    if (lifecycleOwner)
    {
        const auto admitted = FrameLifecycle::Dx12::OwnerOf(This);
        if (!admitted || admitted->retired || admitted->native != lifecycleOwner->native ||
            admitted->owner != lifecycleOwner->owner || admitted->session != lifecycleOwner->session ||
            admitted->generation != lifecycleOwner->generation)
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    if (sdkEntry && (xefgOwner != state.currentFG || state.activeFgOutput != FGOutput::XeFG ||
                    This != state.currentFGSwapchain ||
                    !xefgOwner->IsSdkPresentEntry(This, xefgSource, xefgEntryKey)))
        return DXGI_ERROR_WAS_STILL_DRAWING;
    const bool probe = (Flags & DXGI_PRESENT_TEST) != 0;
    const bool passthrough = state.isShuttingDown || (state.activeFgOutput == FGOutput::XeFG && !xefgSource);
    // An unidentified alias might use this SDK context. Only a proven foreign
    // COM owner can skip both the safety check and latest-status attribution.
    xefg::PresentObservation::Scope fastObservation(
        xefgOwner && !xefgSource.foreign && (probe || passthrough) ? xefgOwner->Observation() : nullptr);
    if ((Flags & DXGI_PRESENT_TEST) != 0)
    {
        return forwardOriginal();
    }
    if (passthrough)
    {
        if (state.activeFgOutput == FGOutput::DLSSG)
        {
            return ForwardDlssgDisplay(This, [&] {
                return forwardOriginal();
            });
        }
        xefg::GenerationAccess::Lease forwarding(
            xefgOwner && !xefgSource.foreign ? xefgOwner->GenerationAccess() : nullptr,
            xefg::GenerationAccess::Operation::Display);
        if (xefgOwner && !xefgSource.foreign && (!forwarding || !xefgOwner->PresentSafe(false)))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        if (xefgSource)
            state.slFGInputs.modernSkipPresent(xefgOwner);
        return forwardOriginal();
    }
    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0 && xefgOwner)
    {
        // Retain the lease through native forwarding: a concurrent rearm
        // between a successful Off and this Present would invalidate the proof.
        LmvEvidence::PresentMutexLease<XeFG_Dx12> admissionLock;
        if (!Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::CoreFgLock,
                [&] { return admissionLock.TryLock(xefgOwner); }))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        MenuOverlayDx::DiscardFrameGenerationTiming();
        xefgOwner->SkipPresentAdmission();
        xefg::GenerationAccess::Lease forwarding(xefgOwner->GenerationAccess(), xefg::GenerationAccess::Operation::Display);
        if (!forwarding || !xefgOwner->PresentSafe(false))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        xefg::PresentObservation::Scope observation(xefgOwner->Observation());
        state.slFGInputs.modernSkipPresent(xefgOwner);
        return forwardOriginal();
    }
    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;
    IFGFeature* nativeSourceLease = nullptr;
    // Admit nonblocking DLSSG calls before any frame/latency/NR bookkeeping.
    // The wrapper's optional swapchain mutex does not cover EvaluateState's
    // unconditional internal FG mutex; always acquire that admission lease.
    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0 && state.activeFgOutput == FGOutput::DLSSG &&
        state.currentFG != nullptr)
    {
        auto* published = state.currentFGSwapchain;
        auto* provider = state.currentFG;
        const auto generation = provider->streamlineInputGeneration.Get();
        const auto stillCurrent = [&] {
            return state.activeFgOutput == FGOutput::DLSSG && provider == state.currentFG &&
                   published == state.currentFGSwapchain && generation == provider->streamlineInputGeneration.Get();
        };
        const auto match = MatchDlssgSource(This, published, stillCurrent);
        if (!stillCurrent())
            return DXGI_ERROR_WAS_STILL_DRAWING;
        if (match == DlssgSourceMatch::Foreign)
        {
            return forwardOriginal();
        }
        auto* owner = state.currentFG;
        if (!Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::CoreFgLock,
                [&] { return guideLock.TryLock(owner); }))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        nativeSourceLease = owner;
    }
    bool xefgPreparationRejected = false;
    auto willPresent = (Flags & DXGI_PRESENT_TEST) == 0;
    // Capture may prepare latency on a render worker. Reject incompatible
    // reentry before advancing source, timing or SDK admission state.
    const auto needsNativeGuideLease = [&] {
        return !state.currentFeature && state.activeFgInput == FGInput::Upscaler &&
               state.swapchainInteropApi == SwapchainInteropApi::None &&
               (state.activeFgOutput == FGOutput::DLSSG ||
                (state.activeFgOutput == FGOutput::XeFG && config->FGUseMutexForSwapchain.value_or_default() &&
                 (config->DlssNrPresent.value_or_default() || DlssNr::Backend::PresentWorkRequested())));
    };
    if (auto* candidate = state.currentFG; candidate && candidate->Mutex.isOwnedByCurrentThread() &&
        candidate->Mutex.getOwner() != 2)
    {
        const bool active = candidate->IsActive() && !candidate->IsPaused();
        const bool needsFrameLock = active && config->FGUseMutexForSwapchain.value_or_default();
        const bool needsSuppressionLock = !active && candidate == xefgOwner && !xefgOwner->PresentSafe(false);
        if (needsFrameLock || needsSuppressionLock || needsNativeGuideLease())
            return DXGI_ERROR_WAS_STILL_DRAWING;
    }

    if (willPresent)
    {
        state.fgLastFrame++;

        double ftDelta = 0.0f;
        auto now = Util::MillisecondsNow();

        if (_lastFGFrameTime > 0.0)
            ftDelta = now - _lastFGFrameTime;

        _lastFGFrameTime = now;
        state.lastFGFrameTime = ftDelta;

        LOG_DEBUG("flags: {:X}, Frametime: {}", Flags, ftDelta);

        IUnknown* device = state.currentD3D12Device ? state.currentD3D12Device : (IUnknown*) state.currentD3D11Device;
        InputCommon::mark_present_start(device);
    }

    // Retain one exact owner through native guide preparation and Present. DLSSG
    // warm hold/rearm mutates the same state as EvaluateState, whose internal
    // mutex is mandatory even when the optional swapchain mutex is disabled.
    // Nonblocking DLSSG admission may already own this lease; never lock twice.
    if (auto* native=state.currentFG; !nativeSourceLease && willPresent && native && needsNativeGuideLease())
    {
        if (!Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::CoreFgLock,
                [&] { return guideLock.LockOrBorrow(native); }))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        nativeSourceLease = native;
    }
    // Final-image NR on the game's frame and XeFG's inputs, before anything below reads FG state
    if (willPresent)
        MenuOverlayDx::FinalImageFrameGen(This,nativeSourceLease);



    IFGFeature* fg = state.currentFG;

    if (fg != nullptr && willPresent && fg->IsActive() && !fg->IsPaused())
    {
        if (auto currentFeature = State::Instance().currentFeature; currentFeature != nullptr)
        {
            std::optional<double> upscalerTimeOpt {};
            state.detailedGpuTimes.clear();

            if (state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 && state.currentD3D11Device != nullptr)
            {
                // The swapchain's API does not identify the current upscaler's timing interface.
                if (auto* dx11Feature = dynamic_cast<IFeature_Dx11*>(currentFeature))
                {
                    Microsoft::WRL::ComPtr<ID3D11DeviceContext> context;
                    state.currentD3D11Device->GetImmediateContext(context.GetAddressOf());
                    if (context)
                    {
                        upscalerTimeOpt = dx11Feature->ReadUpscalerTime(context.Get());
                        if (upscalerTimeOpt.has_value())
                            dx11Feature->ReadDetailedGpuTimes(context.Get(), state.detailedGpuTimes);
                    }
                }
            }
            else if (state.swapchainInteropApi == SwapchainInteropApi::None && state.currentCommandQueue != nullptr)
            {
                if (currentFeature->Api() == API::DX12 && !currentFeature->IsWithDx12())
                {
                    upscalerTimeOpt = currentFeature->ReadUpscalerTime(state.currentCommandQueue);
                    if (upscalerTimeOpt.has_value())
                        currentFeature->ReadDetailedGpuTimes(state.currentCommandQueue, state.detailedGpuTimes);
                }

                if (auto fgGpuTime = fg->ReadGpuTime(state.currentCommandQueue))
                {
                    state.detailedGpuTimes.emplace_back(DetailedGpuTime { fg->Name(), fgGpuTime.value(), false });
                }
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

    if (willPresent && fg != nullptr && fg->IsActive() && !fg->IsPaused() &&
        config->FGUseMutexForSwapchain.value_or_default() &&
        !(fg->Mutex.getOwner() == 2 && fg->Mutex.isOwnedByCurrentThread()))
    {
        LOG_TRACE("Waiting FG->Mutex 2, current: {}", fg->Mutex.getOwner());
        if (!Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::CoreFgLock,
                [&] { return frameLock.LockOrBorrow(fg); }))
            return DXGI_ERROR_WAS_STILL_DRAWING;
        LOG_TRACE("Accuired FG->Mutex: {}", fg->Mutex.getOwner());
    }

    if (auto* xefg = dynamic_cast<XeFG_Dx12*>(fg); willPresent && xefg != nullptr && state.activeFgOutput == FGOutput::XeFG)
        xefg->BeginPresentAdmission();
    const bool fgFeatureActive = fg != nullptr && fg->IsActive() && !fg->IsPaused();
    bool finalImagePrepared = false;

    static bool rtssReported = false;
    if (fgFeatureActive && !rtssReported && RtssLoaded())
    {
        rtssReported = true;
        LOG_WARN("RTSS is hooked into the game while frame generation runs: it stalls frame generation's presents "
                 "(stutter, lower base frame rate). Close RivaTuner Statistics Server, or turn its hooking off for "
                 "this game");
    }

    sl::FrameToken* localToken = nullptr;
    sl::Result tokenResult = sl::Result::eErrorReflexAPI;
    if (willPresent && fg != nullptr && !fgFeatureActive)
        state.dlssgDetectedInterpolationCount = 0;

    const bool dlssgPresent = willPresent && fgFeatureActive && state.activeFgOutput == FGOutput::DLSSG;
    const bool bridgeMarkers = dlssgPresent && state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 &&
                               state.activeFgInput == FGInput::Upscaler && Util::IsDx9BridgeHost();
    const auto beginMarkers = [&]() {
        if (const auto mark = StreamlineProxy::PCLSetMarker(); mark && localToken)
        {
            ScopedOptiScalerReflex optiScalerCall {};
            tokenResult = mark(sl::PCLMarker::ePresentStart, *localToken);
        }
    };
    if (dlssgPresent && !bridgeMarkers &&
        (!ReflexHooks::gameIsSendingMarkers() || !config->FGDLSSGUseGamesReflexMarkers.value_or_default()))
    {
        const auto frameId = static_cast<uint32_t>(fg->FrameCount());
        if (const auto getToken = StreamlineProxy::GetNewFrameToken(); getToken && StreamlineProxy::PCLSetMarker())
        {
            ((IDXGISwapChain4*) This)->GetCurrentBackBufferIndex();
            if (getToken(localToken, &frameId) == sl::Result::eOk)
                beginMarkers();
        }
    }

    if (willPresent) LegacyLatency::PresentStart();

    if (willPresent && fgFeatureActive)
    {
        if (state.activeFgInput == FGInput::FSRFG)
            ffxPresentCallback();
        else if (state.activeFgInput == FGInput::FSRFG30)
            FSR3FG::ffxPresentCallback();

        const auto bridgeDlssg = bridgeMarkers ? dynamic_cast<DLSSG_Dx12*>(fg) : nullptr;
        const bool prepared = bridgeDlssg ? bridgeDlssg->PresentWithToken(localToken) :
            state.slFGInputs.modernRoute() ?
            state.slFGInputs.modernPresent(dynamic_cast<XeFG_Dx12*>(fg)) : fg->Present();
        finalImagePrepared = prepared;
        if (state.activeFgOutput == FGOutput::XeFG)
        {
            if (auto* xefg = dynamic_cast<XeFG_Dx12*>(fg); xefg != nullptr && !prepared)
            {
                xefgPreparationRejected = true;
                xefg->SuppressAdmission();
            }
        }
    }
    else if (willPresent && fg != nullptr)
    {
        // A pause can start while the SDK is still enabled. Try the same
        // real-only transition as a rejected source so a healthy pause can
        // continue displaying. Never mutate admission on somebody else's lease.
        if (xefgOwner == fg && !xefgOwner->PresentSafe(false))
        {
            xefgPreparationRejected = true;
            // A blocking caller may already hold this provider's Present mutex.
            if (fg->Mutex.isOwnedByCurrentThread() && fg->Mutex.getOwner() == 2)
                xefgOwner->SuppressAdmission();
            else
            {
                LmvEvidence::PresentMutexLease<XeFG_Dx12> lease;
                if (Lemmylevni::Diagnostics::HostProgress::Call(
                        Lemmylevni::Diagnostics::HostProgress::Phase::CoreFgLock,
                        [&] { return lease.TryLock(xefgOwner); }))
                    xefgOwner->SuppressAdmission();
            }
        }
        // MFG Unlocker OptiScaler 1.7.1 (pairfix.1): the game's FSR FG present callback draws its UI on every
        // present, also while FG is off (menus, pause); AMD's own swapchain calls it on that path too. Only the
        // recorded UI list is submitted here, no FG dispatch.
        const bool fsrFgUi = (state.activeFgInput == FGInput::FSRFG || state.activeFgInput == FGInput::FSRFG30) &&
                             state.swapchainInteropApi == SwapchainInteropApi::None;
        if (fsrFgUi)
        {
            if (state.activeFgInput == FGInput::FSRFG)
                ffxPresentCallback();
            else
                FSR3FG::ffxPresentCallback();

            if (auto* fg12 = dynamic_cast<IFGFeature_Dx12*>(fg); fg12 != nullptr && !fg12->SubmitPendingUI())
                LOG_WARN("FSR FG UI while FG is off: UI command list submit failed");
        }
        else
            LOG_TRACE("FGHooks::FGPresent: FG feature exists but is inactive/paused; pass-through present only");
    }

    if (willPresent && state.swapchainInteropApi == SwapchainInteropApi::None)
    {
        ResTrack_Dx12::ClearPossibleHudless();
        Hudfix_Dx12::PresentStart();
    }

    if (willPresent && !xefgPreparationRejected && config->ForceVsync.has_value())
    {
        LOG_DEBUG("ForceVsync: {}, VsyncInterval: {}, SCAllowTearing: {}, realExclusiveFullscreen: {}",
                  config->ForceVsync.value(), config->VsyncInterval.value_or_default(), state.SCAllowTearing,
                  state.realExclusiveFullscreen);

        if (!config->ForceVsync.value())
        {
            SyncInterval = 0;

            if (state.SCAllowTearing && !state.realExclusiveFullscreen)
            {
                LOG_DEBUG("Adding DXGI_PRESENT_ALLOW_TEARING");
                Flags |= DXGI_PRESENT_ALLOW_TEARING;
            }
        }
        else
        {
            SyncInterval = config->VsyncInterval.value_or_default();

            if (SyncInterval < 1)
                SyncInterval = 1;

            LOG_DEBUG("Removing DXGI_PRESENT_ALLOW_TEARING");
            Flags &= ~DXGI_PRESENT_ALLOW_TEARING;
        }

        LOG_DEBUG("Final SyncInterval: {}", SyncInterval);
    }

    uint64_t cadenceTicket=0;
    if (willPresent)
    {
        TvCadence::Input cadence {};
        auto* xefg=dynamic_cast<XeFG_Dx12*>(fg);
        cadence.native2x=xefg && state.activeFgOutput==FGOutput::XeFG && fgFeatureActive &&
            state.swapchainInteropApi==SwapchainInteropApi::None && state.currentD3D12Device &&
            xefg->RequestedInterpolationCount()==1 && xefg->AcceptedInterpolationCount()==1 &&
            !IdentifyGpu::getPrimaryGpu().dxgiIsDxvk && !config->ForceXeLL.value_or_default();
        cadence.dynamic=config->FGXeFGDynamicMFG.value_or_default();
        cadence.forceVsync=config->ForceVsync.has_value() && config->ForceVsync.value() &&
                           config->VsyncInterval.value_or_default()==1;
        cadence.syncInterval=SyncInterval;
        cadence.tearing=(Flags & DXGI_PRESENT_ALLOW_TEARING)!=0;
        cadence.explicitCap=config->FramerateLimit.value_or_default();
        cadence.external=state.reflexLimitsFps || state.rtssReflexInjection || RtssLoaded();
        DXGI_SWAP_CHAIN_DESC desc {};
        if (cadence.native2x && SUCCEEDED(This->GetDesc(&desc)))
        {
            cadence.width=desc.BufferDesc.Width;cadence.height=desc.BufferDesc.Height;
            if (auto display=Util::GetActiveDisplayCadence(This,desc.OutputWindow))
            {
                cadence.display=TvCadence::Rate{display->numerator,display->denominator};
                cadence.outputIdentity={display->adapterLuid.LowPart,static_cast<uint32_t>(display->adapterLuid.HighPart),display->targetId};
            }
        }
        // TaskA preserves exact original arguments on rejected preparation. Only an already
        // admitted profile keeps its nominal real cadence across that one generation bypass.
        cadence.generationBypassed=xefgPreparationRejected;
        cadenceTicket=InputCommon::begin_tv_cadence(cadence,xefgSource.owner,xefgSource.epoch);
    }

    // FSR-FG and XeFG with the Reflex output: the game's present as DLSSG reports it
    ID3D12CommandQueue* gameQueue = nullptr;
    uint32_t frameMultiplier = 1;
    void* xefgContext = nullptr;
    InputCommon::XeFGBatchStatusTicket xefgBatchStatusTicket {};
    XeFG_Dx12::PresentTicket xefgTicket {};

    if (auto* fg = state.currentFG; willPresent && fg != nullptr &&
                                   (state.activeFgOutput == FGOutput::FSRFG || state.activeFgOutput == FGOutput::XeFG))
    {
        gameQueue = fg->GetCommandQueue();
        frameMultiplier = fg->IsActive() && !fg->IsPaused() ? fg->GetInterpolatedFrameCount() + 1 : 1;
        if (xefgPreparationRejected && state.activeFgOutput == FGOutput::XeFG) frameMultiplier = 1;
        InputCommon::fg_game_present(gameQueue, false, frameMultiplier);

        if (state.activeFgOutput == FGOutput::XeFG)
        {
            xefgContext = fg->SwapchainContext();
            if (auto* xefg = dynamic_cast<XeFG_Dx12*>(fg); xefg != nullptr)
            {
                xefgTicket = xefg->CapturePresentTicket(xefgSource);
                xefgBatchStatusTicket = InputCommon::capture_xefg_batch_status(xefgTicket.frame.sdkId);
            }
        }
    }

    const bool finalImage = willPresent && (config->DlssNrPresent.value_or_default() || DlssNr::Backend::PresentWorkRequested());
    // Both providers may prepare an older queued ring. A successful foreign
    // swapchain present must not consume the reset staged on our current input.
    const auto finalImageChain = state.currentFGSwapchain;
    const auto finalImageSource = DlssNr::LegacyFrame::SwapchainSource(This);
    const auto finalImageOwnerSource = DlssNr::LegacyFrame::SwapchainSource(finalImageChain);
    const bool finalImageOwned = finalImageChain &&
        (This == finalImageChain || (finalImageSource.identity && finalImageSource == finalImageOwnerSource));
    const auto finalImageTicket = [&]() -> fg::FinalImageHistory::Ticket {
        if (!fg || !finalImagePrepared || !finalImageOwned) return {};
        if (state.activeFgOutput == FGOutput::XeFG)
        {
            if (auto* xefg = dynamic_cast<XeFG_Dx12*>(fg))
                if (const auto accepted = xefg->AcceptedSourceFrame())
                    return fg->FinalImageHistory().Capture(accepted->sourceSerial, accepted->ringIndex);
            return {};
        }
        if (state.activeFgOutput != FGOutput::DLSSG) return {};
        const auto dispatched = fg->LastDispatchedFrame();
        return fg->FinalImageHistory().Capture(dispatched, dispatched % BUFFER_COUNT);
    }();
    if (finalImage)
        MenuOverlayDx::FrameGenerationPresent();

    // The old game's process sends no markers to the host's private Streamline instance.
    // Dispatch first applies Reflex options and chooses the ring frame whose constants were submitted.
    if (bridgeMarkers && finalImagePrepared && finalImageOwned && fg == state.currentFG)
        beginMarkers();

    // A latest-group SDK snapshot is attributable only when no other owner
    // Present overlaps this Present-to-query interval. This does not serialize
    // presentation or change the existing FG mutex/fence behavior.
    xefg::PresentObservation::Scope xefgObservation(xefgOwner ? xefgOwner->Observation() : nullptr);
    auto* dlssgObservationOwner = finalImageOwned && fg == state.currentFG &&
        state.activeFgOutput == FGOutput::DLSSG ? dynamic_cast<DLSSG_Dx12*>(fg) : nullptr;
    auto dlssgPresentObservation = dlssgObservationOwner ? dlssgObservationOwner->BeginPresentObservation()
                                                       : PresentedRate::PresentScope{};
    HRESULT result;
    const auto presentStart = Util::MillisecondsNow();
    bool nativeForwarded=false;
    Lemmylevni::Diagnostics::Frame103::Request(frameMultiplier>0?frameMultiplier-1:0,gameQueue);
    // A failed off can leave the SDK on even when the local provider is inactive.
    // Check again after Dispatch: an on/Reflex failure may have occurred there.
    const auto* hostGuideOwner = willPresent && finalImageOwned && fg == state.currentFG &&
        state.activeFgOutput == FGOutput::DLSSG && state.activeFgInput == FGInput::Upscaler &&
        state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 && Util::IsDx9BridgeHost()
            ? dynamic_cast<DLSSG_Dx12*>(fg) : nullptr;
    xefg::GenerationAccess::Lease forwarding(xefgOwner ? xefgOwner->GenerationAccess() : nullptr,
                                           xefg::GenerationAccess::Operation::Display);
    const auto nativeKey = xefgOwner ? xefgOwner->NativeKey(xefgSource) : xefg::NativePresentKey{};
    const bool canLendPrepared = finalImagePrepared && nativeKey;
    if ((xefgOwner && (!forwarding || !xefgOwner->PresentSafe(canLendPrepared))) ||
        (hostGuideOwner && !hostGuideOwner->HostGuidePresentSafe()))
        result = DXGI_ERROR_WAS_STILL_DRAWING;
    else
    {
        const auto forward = [&] {
            FrameLifecycle::Dx12::NativeForwardScope ownerForward(This, false, lifecycleRole);
            nativeForwarded=true;
            xefg::NativeForwardScope native(canLendPrepared ? nativeKey : xefg::NativePresentKey{});
            if(willPresent && xefgOwner)
                state.slFGInputs.modernDebugPresent(xefgOwner,This,fgFeatureActive);
            if (xefgSource && !finalImagePrepared)
                state.slFGInputs.modernSkipPresent(xefgOwner);
            namespace HP=Lemmylevni::Diagnostics::HostProgress;
            return HP::OriginalPresent({HP::PresentPath::Normal,pPresentParameters!=nullptr,
                lifecycleRole==FrameLifecycle::PresentRole::SdkTransaction}, This, [&] {
                if (pPresentParameters == nullptr) return o_FGSCPresent(This, SyncInterval, Flags);
                return o_FGSCPresent1((IDXGISwapChain1*) This, SyncInterval, Flags, pPresentParameters);
            });
        };
        result = ForwardDlssgDisplay(This, forward, nullptr, !finalImageOwned);
    }
    forwarding.End();
    if(xefgOwner && nativeForwarded)
        state.slFGInputs.modernEndPresent(xefgOwner,result==S_OK);

    if (finalImage)
        MenuOverlayDx::FrameGenerationReturned(result == S_OK && finalImageOwned && state.activeFgOutput == FGOutput::XeFG
                                                  ? finalImageSource : DlssNr::LegacyFrame::SourceStamp{});

    if (gameQueue != nullptr)
        InputCommon::fg_game_present(gameQueue, true, frameMultiplier);

    // A submitted/reset-tagged frame is not proof of successful presentation.
    // Exact provider/frame/generation receipts cannot retire a newer reset.
    if (willPresent && fg != nullptr && fg == state.currentFG && finalImageOwned &&
        finalImageChain == state.currentFGSwapchain &&
        finalImageSource == DlssNr::LegacyFrame::SwapchainSource(This) &&
        finalImageOwnerSource == DlssNr::LegacyFrame::SwapchainSource(finalImageChain))
        fg->FinalImageHistory().Acknowledge(finalImageTicket, finalImagePrepared, result);

    if (state.activeFgOutput == FGOutput::DLSSG && finalImageOwned && fg == state.currentFG &&
        finalImageChain == state.currentFGSwapchain)
    {
        if (auto* dlssg = dynamic_cast<DLSSG_Dx12*>(fg))
            dlssg->ObservePresent(result == S_OK && (config->ShowFps.value_or_default() ||
                Lemmylevni::Telemetry::FrameDrop::Published.Enabled()),&dlssgPresentObservation);
    }
    dlssgPresentObservation.End();

    // How many frames XeFG sends to its presenter for the batch it marked in this present
    bool sdkRetainedReset = false;
    if (xefgContext != nullptr)
    {
        xefg_swapchain_present_status_t status {};
        const auto query = XeFGProxy::GetLastPresentStatus();
        const auto sdkResult = query != nullptr
            ? Lemmylevni::Diagnostics::HostProgress::Call(
                Lemmylevni::Diagnostics::HostProgress::Phase::SdkStatus,
                [&] { return LmvEvidence::ExactStatus(LmvEvidence::Site::XePresentStatus,LmvEvidence::ResultDomain::XeFG,
                    XEFG_SWAPCHAIN_RESULT_SUCCESS,[&]{return query((xefg_swapchain_handle_t) xefgContext, &status);}); })
            : XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED;

        const bool attributable = xefgObservation.Finish() && result == S_OK;
        const auto statusResult = attributable ? sdkResult : XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED;

        bool currentObservation = false;
        bool currentReceipt = false;
        if (auto* xefg = dynamic_cast<XeFG_Dx12*>(fg); xefg != nullptr)
        {
            currentReceipt = xefg->QualifyPresentReceipt(xefgTicket, result);
            // A reset retains the rendered input while skipping interpolation.
            // Only this present's enabled, real-only SDK result can qualify it.
            sdkRetainedReset = xefg == xefgOwner && currentReceipt && statusResult == XEFG_SWAPCHAIN_RESULT_SUCCESS &&
                status.isFrameGenEnabled && status.framesPresented == 1 &&
                (status.frameGenResult == XEFG_SWAPCHAIN_RESULT_SUCCESS ||
                 status.frameGenResult == XEFG_SWAPCHAIN_RESULT_WARNING_TOO_FEW_FRAMES);
            currentObservation = xefg->PublishPresentStatus(xefgTicket, result, statusResult, status);
            xefg->PublishTelemetryPresent(xefgTicket, result, statusResult, status);
            // Share this exact query; a second GetLastPresentStatus would lose
            // the source-frame association and must not be used for the trace.
            if (Lemmylevni::Telemetry::FrameDrop::Published.Enabled())
            {
                Lemmylevni::Telemetry::FrameDrop::Sdk.Publish({reinterpret_cast<std::uintptr_t>(xefgContext),
                    xefgTicket.frame.sourceSerial, Util::MillisecondsNow(),
                    currentObservation ? static_cast<int>(status.framesPresented) : -1,
                    static_cast<int>(statusResult == XEFG_SWAPCHAIN_RESULT_SUCCESS ? status.frameGenResult : statusResult),
                    attributable && currentReceipt && query != nullptr});
            }

            // Inspect the result already queried by the present hook, even when source
            // admission failed. SetEnabled succeeding alone is not interpolation proof.
            // Keep this bounded across contexts/threads; do not issue an extra SDK query.
            // Every present since the last report, not only the sampled one (1.4.7.3): a 2 s
            // sample cannot show FG alternating between frames ("2X flickers").
            static std::atomic<unsigned> seen { 0 }, unprepared { 0 }, sdkOff { 0 }, sdkError { 0 },
                tooFew { 0 }, otherWarning { 0 }, queryFailed { 0 }, zero { 0 }, single { 0 },
                generated { 0 }, queued { 0 }, switches { 0 }, unattributed { 0 };
            static std::atomic<int> lastPresented { -1 };
            {
                const bool ok = statusResult == XEFG_SWAPCHAIN_RESULT_SUCCESS;
                const int presented = ok ? static_cast<int>(status.framesPresented) : -1;
                seen.fetch_add(1, std::memory_order_relaxed);
                if (!xefgTicket.prepared) unprepared.fetch_add(1, std::memory_order_relaxed);
                if (!attributable)
                    unattributed.fetch_add(1, std::memory_order_relaxed);
                else if (!ok)
                    queryFailed.fetch_add(1, std::memory_order_relaxed);
                else
                {
                    if (!status.isFrameGenEnabled) sdkOff.fetch_add(1, std::memory_order_relaxed);
                    if (status.frameGenResult == XEFG_SWAPCHAIN_RESULT_WARNING_TOO_FEW_FRAMES)
                        tooFew.fetch_add(1, std::memory_order_relaxed);
                    else if (status.frameGenResult > XEFG_SWAPCHAIN_RESULT_SUCCESS)
                        otherWarning.fetch_add(1, std::memory_order_relaxed);
                    else if (status.frameGenResult < XEFG_SWAPCHAIN_RESULT_SUCCESS)
                        sdkError.fetch_add(1, std::memory_order_relaxed);
                    if (presented == 0) zero.fetch_add(1, std::memory_order_relaxed);
                    else if (presented == 1) single.fetch_add(1, std::memory_order_relaxed);
                    else generated.fetch_add(1, std::memory_order_relaxed);
                    queued.fetch_add(status.framesPresented, std::memory_order_relaxed);
                    if (lastPresented.exchange(presented, std::memory_order_relaxed) != presented)
                        switches.fetch_add(1, std::memory_order_relaxed);
                    auto& st = State::Instance();
                    const float sample = static_cast<float>(presented);
                    const float avg = st.xefgPresentedAvg.load(std::memory_order_relaxed);
                    st.xefgPresentedAvg.store(avg <= 0.f ? sample : avg + (sample - avg) * 0.05f, std::memory_order_relaxed);
                    st.xefgPresentedStampMs.store(Util::MillisecondsNow(), std::memory_order_relaxed);
                }
            }
            static std::atomic<ULONGLONG> lastReport { 0 };
            const auto now = GetTickCount64();
            auto previousReport = lastReport.load(std::memory_order_relaxed);
            if (now >= previousReport && now - previousReport >= 2000 &&
                lastReport.compare_exchange_strong(previousReport, now, std::memory_order_relaxed))
            {
                const bool queried = statusResult == XEFG_SWAPCHAIN_RESULT_SUCCESS;
                LOG_INFO("XeFG tanı: hazırlık={}, doğrulanmış başarılı sonuç={}, sunum=0x{:X}, sorgu={}, SDK etkin={}, SDK sonuç={}, "
                         "SDK kare={}, kaynak={}, istenen ara kare={}, kabul edilen={}",
                         xefgTicket.prepared, currentObservation, static_cast<unsigned>(result),
                         static_cast<int>(statusResult), queried ? static_cast<int>(status.isFrameGenEnabled) : -1,
                         queried ? static_cast<int>(status.frameGenResult) : -1,
                         queried ? static_cast<int>(status.framesPresented) : -1,
                         xefgTicket.frame.sourceSerial, xefg->RequestedInterpolationCount(), xefg->AcceptedInterpolationCount());
                LOG_INFO("XeFG sayım (son rapordan beri her sunum): sunum={}, ara kareli={}, tek kare={}, sıfır kare={}, "
                         "sorgulanamayan={}, hazırlıksız={}, SDK kapalı={}, SDK az kare uyarısı={}, diğer SDK uyarısı={}, "
                         "SDK hata={}, SDK kuyruk toplamı={}, kare sayısı değişimi={}, eşleştirilemeyen={}",
                         seen.exchange(0), generated.exchange(0), single.exchange(0), zero.exchange(0),
                         queryFailed.exchange(0), unprepared.exchange(0), sdkOff.exchange(0), tooFew.exchange(0),
                         otherWarning.exchange(0), sdkError.exchange(0), queued.exchange(0), switches.exchange(0),
                         unattributed.exchange(0));
            }
        }

        // A reset can yield one real frame and a generation warning. The
        // successful query still reports that exact batch's output count.
        const int capturedInterpolations = xefgTicket.sample.acceptedInterpolations;
        const bool countBoundKnown = !xefgTicket.sample.generationEnabled || capturedInterpolations >= 0;
        const uint32_t maximumBatchFrames = xefgTicket.sample.generationEnabled && capturedInterpolations >= 0
            ? static_cast<uint32_t>(capturedInterpolations) + 1u : 1u;
        if (currentReceipt && attributable && result == S_OK && sdkResult == XEFG_SWAPCHAIN_RESULT_SUCCESS &&
            countBoundKnown && status.framesPresented <= maximumBatchFrames)
        {
            InputCommon::xefg_present_status(xefgBatchStatusTicket, status.framesPresented);
        }
    }

    if (auto* xefg=dynamic_cast<XeFG_Dx12*>(fg); xefg!=nullptr && nativeSourceLease==fg)
        xefg->AcknowledgeFinalImage(xefgTicket, result, sdkRetainedReset);

    if (result == S_OK)
    {
        LOG_DEBUG("Result: {:X}", result);
    }
    else
    {
        if (result == DXGI_ERROR_DEVICE_REMOVED && state.currentD3D12Device != nullptr)
            Util::GetDeviceRemovedReason(state.currentD3D12Device);
    }

    if (tokenResult == sl::Result::eOk && localToken != nullptr)
    {
        ScopedOptiScalerReflex optiScalerCall {};
        if (const auto mark = StreamlineProxy::PCLSetMarker())
            mark(sl::PCLMarker::ePresentEnd, *localToken);
        // Complete the marker pair even when the caller forbids pacing waits.
        if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) == 0)
        {
            if (const auto sleep = StreamlineProxy::ReflexSleep())
                sleep(*localToken);
        }
    }

    if (state.swapchainInteropApi == SwapchainInteropApi::None)
        Hudfix_Dx12::PresentEnd();

    InputCommon::end_tv_cadence(cadenceTicket,result==S_OK);

    // DXVK's DXGI presents through Vulkan where the limiter already sleeps
    if (willPresent && (Flags & DXGI_PRESENT_DO_NOT_WAIT) == 0 && !InputCommon::tv_cadence_owns_cap() &&
        !state.reflexLimitsFps && state.activeFgOutput != FGOutput::NoFG &&
        !IdentifyGpu::getPrimaryGpu().dxgiIsDxvk && !InputCommon::can_limit_fps())
    {
        FrameLimit::sleep(fg != nullptr ? fg->IsActive() && !fg->IsPaused() : false);
    }

    // The present call and the FPS limiter sleep, the part of the frame the game waited here (Dynamic MFG)
    if (willPresent)
        state.lastFGPresentMs = Util::MillisecondsNow() - presentStart;

    if ((config->SimulateWaitableObject.value_or_default() ||
         (state.gameEngine == GameEngineType::Unity && state.activeFgOutput == FGOutput::XeFG)) &&
        _semaphore != nullptr)
    {
        ReleaseSemaphore(_semaphore, 1, nullptr);
    }

    frameLock.Release();
    guideLock.Release();

    // End/Sleep happens after the measured Present and after releasing the FG mutex.
    // InputCommon accounts for the sleep separately; Dynamic MFG must not count it twice.
    if (willPresent) LegacyLatency::PresentEnd(result == S_OK);

    LOG_DEBUG("Present finished");

    return result;
}

ULONG FGHooks::hkFGRelease(IUnknown* This)
{
    // Consume one caller reference. Context retirement belongs to the provider;
    // the observed publication count only tells us when to consider reuse.
    const auto lifecycleOwner = FrameLifecycle::Owners().Snapshot(reinterpret_cast<std::uintptr_t>(This));
    auto record = FGRetention::ForRelease(This);
    const auto remaining = o_FGRelease(This);
    if (record)
    {
        if (remaining && remaining == record->sdkRefs + unsigned(record->pinned.load()))
            record->released.store(true);
        if (!remaining) FGRetention::registry.active.compare_exchange_strong(record, nullptr);
    }
    if (remaining == 0)
    {
        if (lifecycleOwner)
            FrameLifecycle::Owners().Remove(lifecycleOwner->native, lifecycleOwner->owner);
        auto& state = State::Instance();
        // Compare identities only: This is already dead.
        if (state.currentFGSwapchain == This) state.currentFGSwapchain = nullptr;
        if (state.currentSwapchain == This) state.currentSwapchain = nullptr;
        if (state.currentRealSwapchain == This) state.currentRealSwapchain = nullptr;
        if (state.currentWrappedSwapchain == This) state.currentWrappedSwapchain = nullptr;
        ClearDx12InteropPresentSC(This);
        if (fgQueueOwner == This)
        {
            fgQueueOwner = nullptr;
            fgQueueOwnerIdentity = 0;
            fgIdleQueues.reset();
        }
    }
    return remaining;
}
