#include "pch.h"
#include <low_latency/input/input_common.h>
#include <framegen/dlssg/DLSSG_Dx12.h>
#include <framegen/xefg/XeFG_Dx12.h>
#include <framegen/xefg/XeFGRejectReport.h>
#include <dlssnr/amd/PresentExperimental.h>
#include <dlssnr/amd/FinalImageGuideReadScope.h>
#include <dlssnr/amd/Dx12SceneDepth.h>
#include <dlssnr/amd/AmdBridge.h>
#include <dlssnr/backend/Selector.h>
#include "menu_overlay_base.h"
#include "menu_overlay_dx.h"

#include <Util.h>
#include <Logger.h>
#include <Config.h>
#include <hooks/FG_Hooks.h>
#include <proxies/XeFGPacing.h>
#include <misc/Screenshot.h>
#include <telemetry/NativeGuideDiagnostics.h>

#include <format>
#include <mutex>
#include <string_view>
#include <imgui/imgui_impl_dx11.h>
#include <imgui/imgui_impl_dx12.h>
#include <imgui/imgui_impl_win32.h>

#include "menu_common.h"
#include <shaders/menu_blur/MenuBlur_Dx11.h>
#include <shaders/menu_blur/MenuBlur_Dx12.h>

// menu
// Sized for the largest swapchain DXGI allows, the menu can draw on chains created by other layers
static int const NUM_BACK_BUFFERS = 16; // DXGI_MAX_SWAP_CHAIN_BUFFERS
static int const SRV_HEAP_SIZE = 64;
static bool _dx11Device = false;
static bool _dx12Device = false;

// for dx11
static ID3D11Device* g_pd3dDevice = nullptr;
static ID3D11DeviceContext* g_pd3dDeviceContext = nullptr;
static ID3D11RenderTargetView* g_pd3dRenderTarget = nullptr;
// A D3D10 game's frame on OptiScaler's own D3D11 device (AmdPresentExperimental::Bridge10): the menu draws there, on
// the device the frame crossed to, instead of the swapchain's back buffer. _targetView is the texture the view is on.
static ID3D11Texture2D* _dx10Target = nullptr;
static ID3D11Texture2D* _targetView = nullptr;
static std::unique_ptr<MenuBlur_Dx11> g_menuBlurDx11;

// for dx12
static ID3D12Device* g_pd3dDeviceParam = nullptr;
static ID3D12DescriptorHeap* g_pd3dRtvDescHeap = nullptr;
static ID3D12DescriptorHeap* g_pd3dSrvDescHeap = nullptr;
static DescriptorHeapAllocator g_pd3dSrvDescHeapAlloc;
// Owned queue/device references bind all resources and fence values to one renderer generation.
static ID3D12CommandQueue* g_pd3dCommandQueue = nullptr;
static ID3D12GraphicsCommandList* g_pd3dCommandList = nullptr;
static ID3D12CommandAllocator* g_commandAllocators[NUM_BACK_BUFFERS] = {};
static ID3D12Resource* g_mainRenderTargetResource[NUM_BACK_BUFFERS] = {};
static D3D12_CPU_DESCRIPTOR_HANDLE g_mainRenderTargetDescriptor[NUM_BACK_BUFFERS] = {};
static std::unique_ptr<MenuBlur_Dx12> g_menuBlur;

// Tracks GPU completion of menu command lists so an allocator is never reset while still executing
static ID3D12Fence* g_menuFence = nullptr;
static HANDLE g_menuFenceEvent = nullptr;
static UINT64 g_menuFenceValue = 0;
static UINT64 g_menuLastSubmittedValue = 0;
static UINT64 g_allocatorFenceValues[NUM_BACK_BUFFERS] = {};
// Match allocator/descriptor reuse to submitted menu draws, not the game's shorter
// back-buffer cycle. Each slot still waits for its own fence before reuse.
static UINT g_menuSlot = 0;
// A failed Signal leaves the just-submitted list without completion proof. Keep
// its queue alive and quarantine the renderer until a later ordered marker retires.
static ID3D12CommandQueue* g_menuUntrackedQueue = nullptr;
static UINT64 g_menuRecoveryFenceValue = 0;
static bool g_menuCleanupPending = false;
static bool g_menuCleanupClearQueue = false;
static FrameLifecycle::Dx12::RecordingUse103 g_menuCleanupRecording103;
static bool g_menuRecordingEnded103 = false;

static HRESULT WaitForMenuFence(UINT64 value, bool waitForCompletion)
{
    if (g_menuFence == nullptr)
        return value == 0 ? S_OK : E_FAIL;

    UINT64 completed = g_menuFence->GetCompletedValue();
    if (completed == UINT64(-1))
        return DXGI_ERROR_DEVICE_REMOVED;
    if (completed >= value)
        return S_OK;
    if (!waitForCompletion || g_menuFenceEvent == nullptr)
        return DXGI_ERROR_WAS_STILL_DRAWING;

    if (g_menuFence->SetEventOnCompletion(value, g_menuFenceEvent) != S_OK ||
        WaitForSingleObject(g_menuFenceEvent, 2000) != WAIT_OBJECT_0)
        return DXGI_ERROR_WAS_STILL_DRAWING;

    // A stale event or device removal can wake the wait without completing this work.
    completed = g_menuFence->GetCompletedValue();
    if (completed == UINT64(-1))
        return DXGI_ERROR_DEVICE_REMOVED;
    return completed >= value ? S_OK : DXGI_ERROR_WAS_STILL_DRAWING;
}

static bool RetireUntrackedMenuSubmission(bool waitForCompletion = false)
{
    if (g_menuUntrackedQueue == nullptr)
        return true;

    if (g_menuRecoveryFenceValue == 0)
    {
        FrameLifecycle::Dx12::Uses().RecoverQueue(g_menuUntrackedQueue);
        const auto result = g_menuUntrackedQueue->Signal(g_menuFence, ++g_menuFenceValue);
        if (result != S_OK)
            return false;

        g_menuRecoveryFenceValue = g_menuFenceValue;
        g_menuLastSubmittedValue = g_menuRecoveryFenceValue;
    }

    if (FAILED(WaitForMenuFence(g_menuRecoveryFenceValue, waitForCompletion)))
        return false;

    SAFE_RELEASE(g_menuUntrackedQueue);
    g_menuRecoveryFenceValue = 0;
    LOG_INFO("Menu queue recovery marker completed; resuming overlay");
    return true;
}

static HRESULT PrepareMenuCleanup(bool clearQueue, bool waitForCompletion)
{
    if (g_pd3dCommandQueue)
        FrameLifecycle::Dx12::Uses().RecoverQueue(g_pd3dCommandQueue);
    const HRESULT tracked = WaitForMenuFence(g_menuLastSubmittedValue, false);
    if (g_menuUntrackedQueue != nullptr || g_menuCleanupPending || FAILED(tracked))
    {
        g_menuCleanupPending = true;
        g_menuCleanupClearQueue |= clearQueue;
    }

    if (!RetireUntrackedMenuSubmission(waitForCompletion))
        return g_menuFence != nullptr && g_menuFence->GetCompletedValue() == UINT64(-1)
                   ? DXGI_ERROR_DEVICE_REMOVED
                   : DXGI_ERROR_WAS_STILL_DRAWING;

    return WaitForMenuFence(g_menuLastSubmittedValue, waitForCompletion);
}

// current command queue for dx12 swapchain
static IUnknown* currentSCCommandQueue = nullptr;

// status
static bool _isInited = false;
// With final-image NR, XeFG draws the overlay from its own present thread while the game thread may release it for a
// resize.
static std::recursive_mutex _overlayMutex;

// Source identities are borrowed and never dereferenced. Tickets survive replacement
// so a deferred wrapper can observe proven retirement without touching the new menu.
struct MenuOverlayDx::RenderTargetGeneration
{
    IUnknown* source = nullptr;
    bool retired = false; // protected by _overlayMutex
};
static std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> g_menuGeneration;

static HRESULT BindMenuGeneration(IUnknown* source)
{
    if (!source) return E_POINTER;
    if (g_menuGeneration)
        return g_menuGeneration->source == source ? S_OK : DXGI_ERROR_WAS_STILL_DRAWING;
    g_menuGeneration = std::make_shared<MenuOverlayDx::RenderTargetGeneration>();
    g_menuGeneration->source = source;
    return S_OK;
}

static void RetireMenuGeneration()
{
    if (g_menuGeneration)
    {
        g_menuGeneration->retired = true;
        g_menuGeneration.reset();
    }
}

static std::atomic<bool> _heldForResize = false;
static bool _d3d12Captured = false;

// Presents that reached the swapchain frame generation presents to and the longest time between two of them, for the
// final-image rate line.
static std::atomic<UINT64> _fgOutputPresents = 0;
static std::atomic<double> _fgLongestGapMs = 0, _fgLastOutputMs = 0;
// XeFG presents one frame of each burst from the game's thread, inside the game's Present, and the others from a thread
// of its own right after it, so above 2X a whole burst reaches the screen within a millisecond or two. With final-image
// NR on D3D12, or D3D11 through D3D12, those others are spread over the time the game spends outside frame generation's
// Present, on XeFG's thread only, and the pacing hooks in XeFG (XeFGPacing.h) only forward meanwhile, unless
// XeFG\ExtraPacing=true asks for them. A wait ends when the game's next frame reaches frame generation, so the game
// never waits for it.
static std::atomic<DWORD> _fgGameThread = 0;
static std::atomic<double> _fgPeriodMs = 0, _fgReturnedMs = 0, _fgSpacingUntilMs = 0;
static std::atomic<UINT64> _fgFrames = 0;
static std::atomic<double> _fgLastIntervalMs = 0;

// A change in the source frame wakes all pacing workers. The manual-reset event is
// created only when a worker first needs a timed wait; earlier notifications live in _fgFrames.
static struct FrameArrival
{
    std::atomic<HANDLE> handle { nullptr };

    HANDLE ForWait()
    {
        HANDLE current = handle.load();
        if (current)
            return current;
        HANDLE created = CreateEventW(nullptr, TRUE, FALSE, nullptr);
        if (created && !handle.compare_exchange_strong(current, created))
            CloseHandle(created);
        return current ? current : created;
    }

    ~FrameArrival()
    {
        if (HANDLE current = handle.load())
            CloseHandle(current);
    }
} _fgArrival;

// This pair describes the interval outside the preceding provider Present on the source thread.
// A thread change, resize, source replacement, failed Present or long pause starts a new pair.
struct NativeFrameReturn
{
    DlssNr::LegacyFrame::SourceStamp source {};
    double atMs = 0;
    UINT64 ticket = 0;
    static inline std::atomic<UINT64> latest { 0 };

    double IntervalFor(DlssNr::LegacyFrame::SourceStamp current) const
    {
        const double interval = Util::MillisecondsNow() - atMs;
        return ticket == latest.load() && atMs > 0 && current.identity && current.generation && current == source &&
               interval > 0 && interval <= 250 ? interval : 0.0;
    }
};
static thread_local NativeFrameReturn _nativeFrameReturn;

void MenuOverlayDx::FrameGenerationReturned(DlssNr::LegacyFrame::SourceStamp source)
{
    const double now = Util::MillisecondsNow();
    _nativeFrameReturn = { source, now, ++NativeFrameReturn::latest };
    _fgReturnedMs = now;
}

void MenuOverlayDx::DiscardFrameGenerationTiming()
{
    ++NativeFrameReturn::latest;
}

void MenuOverlayDx::FrameGenerationPresent()
{
    const double now = Util::MillisecondsNow();
    const double returnedAt = _fgReturnedMs.load();
    const double interval = now - returnedAt;
    const bool valid = returnedAt > 0 && interval > 0 && interval <= 250;
    const double previous = _fgLastIntervalMs.exchange(valid ? interval : 0);
    // A single long frame may be a hitch. Two similar long intervals establish
    // slow input cadence while the final-image pacing owner is still active.
    const bool regular = interval <= 100 || (previous > 100 && std::abs(interval - previous) <= previous * 0.25);
    const double estimate = _fgPeriodMs.load();
    _fgPeriodMs = !valid || !regular ? 0 : estimate > 0 ? 0.9 * estimate + 0.1 * interval : interval;
    _fgFrames++;
    if (HANDLE arrival = _fgArrival.handle.load())
        SetEvent(arrival);
}

void MenuOverlayDx::SpaceFrameGenerationPresent(UINT flags)
{
    if (InputCommon::tv_cadence_profile()) return;
    static std::atomic<double> burstStart = 0;
    static std::atomic<UINT> burstIndex = 0;
    static std::atomic<UINT64> burstFrame = 0;
    const double now = Util::MillisecondsNow();
    const auto& state = State::Instance();
    if ((flags & (DXGI_PRESENT_TEST | DXGI_PRESENT_DO_NOT_WAIT)) || now > _fgSpacingUntilMs ||
        state.currentFGSwapchain == nullptr)
        return;
    if (GetCurrentThreadId() == _fgGameThread)
    {
        burstStart = now;
        burstIndex = 0;
        burstFrame = _fgFrames.load();
        return;
    }
    auto fg = state.currentFG;
    const double period = _fgPeriodMs;
    const UINT64 sourceFrame = burstFrame.load();
    if (burstStart == 0 || period <= 0 || fg == nullptr || _fgFrames != sourceFrame)
        return;
    const UINT count = fg->GetInterpolatedFrameCount();
    const double until = burstStart + ++burstIndex * period / (count + 1);
    if (burstIndex > count || until <= now || until - now > period)
        return;
    // Wait until the deadline or the next real frame, then spin for the last half millisecond.
    struct Timer
    {
        HANDLE handle =
            CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
        ~Timer()
        {
            if (handle)
                CloseHandle(handle);
        }
    };
    static thread_local Timer timer;
    HANDLE arrival = _fgArrival.ForWait();
    for (double left = until - Util::MillisecondsNow(); left > 0 && _fgFrames == sourceFrame;
         left = until - Util::MillisecondsNow())
    {
        if (left <= 0.5 || !timer.handle)
        {
            YieldProcessor();
            continue;
        }

        // Clear a prior wake, then recheck the generation. A source arriving after
        // this check sets the event even if it arrives before the OS wait begins.
        if (arrival && !ResetEvent(arrival))
            arrival = nullptr;
        if (_fgFrames != sourceFrame)
            break;

        // Bound each wait even if a second worker clears the manual signal for a later frame.
        LARGE_INTEGER due { .QuadPart = -std::max<LONGLONG>(1, static_cast<LONGLONG>(std::min(left - 0.5, 1.0) * 10000)) };
        if (SetWaitableTimerEx(timer.handle, &due, 0, nullptr, nullptr, nullptr, 0))
        {
            if (arrival)
            {
                const HANDLE handles[] = { arrival, timer.handle };
                if (WaitForMultipleObjects(2, handles, FALSE, 100) == WAIT_FAILED)
                    arrival = nullptr;
            }
            else
                WaitForSingleObject(timer.handle, 100);
        }
        else
            YieldProcessor();
    }
}

void MenuOverlayDx::SpaceFrameGeneration()
{
    _fgGameThread = GetCurrentThreadId();
    if (!Config::Instance()->FGXeFGExtraPacing.value_or(false))
    {
        _fgSpacingUntilMs = Util::MillisecondsNow() + 250;
        XeFGPacing::BypassFor(0.25);
    }
}

// for showing
static bool _showRenderImGuiDebugOnce = true;

static IID streamlineRiid {};
static bool CheckForRealObject(std::string functionName, IUnknown* pObject, IUnknown** ppRealObject)
{
    if (streamlineRiid.Data1 == 0)
    {
        auto iidResult = IIDFromString(L"{ADEC44E2-61F0-45C3-AD9F-1B37379284FF}", &streamlineRiid);

        if (iidResult != S_OK)
            return false;
    }

    auto qResult = pObject->QueryInterface(streamlineRiid, (void**) ppRealObject);

    if (qResult == S_OK && *ppRealObject != nullptr)
    {
        LOG_INFO("{} Streamline proxy found!", functionName);
        // The caller owns this QI reference across old-renderer retirement.
        return true;
    }

    return false;
}

static int GetCorrectDXGIFormat(int eCurrentFormat)
{
    switch (eCurrentFormat)
    {
    case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
        return DXGI_FORMAT_R8G8B8A8_UNORM;
    }

    return eCurrentFormat;
}

static void CreateRenderTargetDx12(ID3D12Device* device, IDXGISwapChain* pSwapChain)
{
    LOG_FUNC();

    DXGI_SWAP_CHAIN_DESC sd;
    HRESULT hr = pSwapChain->GetDesc(&sd);

    if (hr != S_OK)
    {
        LOG_ERROR("pSwapChain->GetDesc: {0:X}", (unsigned long) hr);
        return;
    }

    if (sd.BufferCount > NUM_BACK_BUFFERS)
    {
        LOG_ERROR("Swapchain has {} buffers, menu supports {}", sd.BufferCount, NUM_BACK_BUFFERS);
        return;
    }

    for (UINT i = 0; i < sd.BufferCount; ++i)
    {
        ID3D12Resource* pBackBuffer = nullptr;
        auto result = pSwapChain->GetBuffer(i, IID_PPV_ARGS(&pBackBuffer));

        if (result != S_OK)
        {
            LOG_ERROR("pSwapChain->GetBuffer: {:X}", (unsigned long) result);
            return;
        }

        if (pBackBuffer != nullptr)
        {
            D3D12_RENDER_TARGET_VIEW_DESC desc = {};
            desc.Format = static_cast<DXGI_FORMAT>(GetCorrectDXGIFormat(sd.BufferDesc.Format));
            desc.ViewDimension = D3D12_RTV_DIMENSION_TEXTURE2D;

            device->CreateRenderTargetView(pBackBuffer, &desc, g_mainRenderTargetDescriptor[i]);
            g_mainRenderTargetResource[i] = pBackBuffer;
        }
    }

    LOG_INFO("done!");
}

static HRESULT CleanupRenderTargetDx12(bool clearQueue)
{
    // Both modes surrender owned resources. Successful Signal only records work;
    // it does not make that work complete, and neither does an event wake alone.
    const HRESULT prepared = PrepareMenuCleanup(clearQueue, false);
    if (FAILED(prepared))
    {
        LOG_WARN("Deferring menu cleanup: submitted work has not retired");
        return prepared;
    }

    // Initialization status must not bypass cleanup of partially created objects.
    if (State::Instance().isShuttingDown)
        return g_menuCleanupPending ? DXGI_ERROR_WAS_STILL_DRAWING : S_OK;

    clearQueue |= g_menuCleanupClearQueue;

    // Completed GPU work does not revoke a closed list's ability to replay its
    // old backbuffer references. Revoke the owned recording before surrendering
    // any resource or returning its descriptors to ImGui.
    auto& uses = FrameLifecycle::Dx12::Uses();
    if (!g_menuRecordingEnded103 && g_pd3dCommandList != nullptr)
    {
        const auto identity = reinterpret_cast<std::uintptr_t>(g_pd3dCommandList);
        if (!g_menuCleanupRecording103)
            g_menuCleanupRecording103 = uses.CaptureRecording(identity, uses.Generation(identity));
        if (clearQueue)
        {
            SAFE_RELEASE(g_pd3dCommandList);
            g_menuRecordingEnded103 = true;
        }
        else
        {
            if (g_menuSlot >= NUM_BACK_BUFFERS || g_commandAllocators[g_menuSlot] == nullptr)
            {
                g_menuCleanupPending = true;
                g_menuCleanupClearQueue = true;
                return DXGI_ERROR_WAS_STILL_DRAWING;
            }
            auto discarded = g_pd3dCommandList->Reset(g_commandAllocators[g_menuSlot], nullptr);
            if (SUCCEEDED(discarded))
            {
                g_menuRecordingEnded103 = true;
                discarded = g_pd3dCommandList->Close();
            }
            if (FAILED(discarded))
            {
                g_menuCleanupPending = true;
                g_menuCleanupClearQueue = true;
                return discarded;
            }
        }
    }
    uses.Collect();
    // GPU/replay retirement precedes native COM release on the bounded worker.
    // DXGI Resize needs those actual backbuffer refs gone, not merely eligible.
    if (!uses.NativeReleasesComplete(g_menuCleanupRecording103))
    {
        g_menuCleanupPending = true;
        g_menuCleanupClearQueue |= clearQueue;
        return DXGI_ERROR_WAS_STILL_DRAWING;
    }
    for (auto* backbuffer : g_mainRenderTargetResource)
    {
        if (backbuffer && !uses.CanReuse(backbuffer))
        {
            g_menuCleanupPending = true;
            g_menuCleanupClearQueue |= clearQueue;
            return DXGI_ERROR_WAS_STILL_DRAWING;
        }
    }

    for (UINT i = 0; i < NUM_BACK_BUFFERS; ++i)
    {
        SAFE_RELEASE(g_mainRenderTargetResource[i]);
    }

    LOG_TRACE("clearQueue: {}", clearQueue);

    if (clearQueue)
    {
        // Uses a descriptor from the ImGui heap, needs to go before it
        MenuCommon::SetBackgroundBlur(ImTextureID_Invalid);
        g_menuBlur.reset();

        if (MenuOverlayBase::IsInited() && g_pd3dDeviceParam != nullptr && g_pd3dSrvDescHeap != nullptr &&
            ImGui::GetIO().BackendRendererUserData)
        {
            // std::this_thread::sleep_for(std::chrono::milliseconds(500));
            ImGui_ImplDX12_Shutdown(false);
        }

        SAFE_RELEASE(g_pd3dRtvDescHeap);
        SAFE_RELEASE(g_pd3dSrvDescHeap);

        for (UINT i = 0; i < NUM_BACK_BUFFERS; ++i)
        {
            SAFE_RELEASE(g_commandAllocators[i]);
        }

        SAFE_RELEASE(g_pd3dCommandList);

        SAFE_RELEASE(g_menuFence);

        if (g_menuFenceEvent != nullptr)
        {
            CloseHandle(g_menuFenceEvent);
            g_menuFenceEvent = nullptr;
        }

        g_menuFenceValue = 0;
        g_menuLastSubmittedValue = 0;
        memset(g_allocatorFenceValues, 0, sizeof(g_allocatorFenceValues));
        g_menuSlot = 0;

        SAFE_RELEASE(g_pd3dCommandQueue);
        currentSCCommandQueue = nullptr;

        g_pd3dSrvDescHeapAlloc.Destroy();

        SAFE_RELEASE(g_pd3dDeviceParam);

        _dx12Device = false;
        _isInited = false;
        RetireMenuGeneration();
    }

    g_menuCleanupPending = false;
    g_menuCleanupClearQueue = false;
    g_menuCleanupRecording103.reset();
    g_menuRecordingEnded103 = false;
    return S_OK;
}

static bool FinishDeferredMenuCleanup()
{
    if (!RetireUntrackedMenuSubmission())
        return false;

    // Teardown callers cannot always retry. Consume their request before a new
    // HWND/device can reuse this renderer, even when retirement happened later.
    return !g_menuCleanupPending || SUCCEEDED(CleanupRenderTargetDx12(g_menuCleanupClearQueue));
}

static void CreateRenderTargetDx11(IDXGISwapChain* pSwapChain)
{
    if (_dx10Target)
    {
        g_pd3dDevice->CreateRenderTargetView(_dx10Target, nullptr, &g_pd3dRenderTarget);
        _targetView = _dx10Target;
        return;
    }

    ID3D11Texture2D* pBackBuffer = NULL;
    pSwapChain->GetBuffer(0, IID_PPV_ARGS(&pBackBuffer));

    if (pBackBuffer)
    {
        DXGI_SWAP_CHAIN_DESC sd;
        pSwapChain->GetDesc(&sd);

        D3D11_RENDER_TARGET_VIEW_DESC desc = {};
        desc.Format = static_cast<DXGI_FORMAT>(GetCorrectDXGIFormat(sd.BufferDesc.Format));
        desc.ViewDimension = D3D11_RTV_DIMENSION_TEXTURE2D;

        g_pd3dDevice->CreateRenderTargetView(pBackBuffer, &desc, &g_pd3dRenderTarget);
        pBackBuffer->Release();
    }
}

static void CleanupRenderTargetDx11(bool shutDown)
{
    if (!_isInited || !_dx11Device || State::Instance().isShuttingDown)
        return;

    if (!shutDown)
        LOG_FUNC();

    SAFE_RELEASE(g_pd3dRenderTarget);

    MenuCommon::SetBackgroundBlur(ImTextureID_Invalid);
    g_menuBlurDx11.reset();

    if (g_pd3dDevice != nullptr)
        g_pd3dDevice = nullptr;

    _dx11Device = false;
    _isInited = false;
    RetireMenuGeneration();
}

static void RenderImGui_DX11(IDXGISwapChain* pSwapChain)
{
    bool drawMenu = false;

    do
    {
        if (!MenuOverlayBase::IsInited())
            break;

        // Draw only when menu activated
        // if (!MenuOverlayBase::IsVisible())
        //    break;

        if (!_dx11Device || g_pd3dDevice == nullptr)
            break;

        drawMenu = true;

    } while (false);

    if (!drawMenu)
    {
        MenuOverlayBase::HideMenu();
        return;
    }

    LOG_FUNC();

    ImGuiIO& io = ImGui::GetIO();
    (void) io;

    if (io.BackendRendererUserData == nullptr)
    {
        if (_dx10Target ? g_pd3dDevice != nullptr : pSwapChain->GetDevice(IID_PPV_ARGS(&g_pd3dDevice)) == S_OK)
        {
            if (!_dx10Target)
                g_pd3dDevice->Release();
            g_pd3dDevice->GetImmediateContext(&g_pd3dDeviceContext);
            g_pd3dDeviceContext->Release();
            ImGui_ImplDX11_Init(g_pd3dDevice, g_pd3dDeviceContext);
        }
    }

    if (_isInited)
    {
        // The D3D10 bridge makes its shared texture again on a resize.
        if (_dx10Target && _targetView != _dx10Target)
            SAFE_RELEASE(g_pd3dRenderTarget);
        if (!g_pd3dRenderTarget)
            CreateRenderTargetDx11(pSwapChain);

        if (ImGui::GetCurrentContext() && g_pd3dRenderTarget)
        {
            ImGui_ImplDX11_NewFrame();
            ImGui_ImplWin32_NewFrame();

            ID3D11Texture2D* backBuffer = nullptr;
            pSwapChain->GetBuffer(0, IID_PPV_ARGS(&backBuffer));

            // Blur textures are only created once the menu is opened, menu decides if they are used
            bool blurReady = false;
            if (backBuffer != nullptr && (g_menuBlurDx11 || MenuOverlayBase::IsVisible()))
            {
                if (!g_menuBlurDx11)
                    g_menuBlurDx11 = std::make_unique<MenuBlur_Dx11>("MenuBlur", g_pd3dDevice);

                blurReady = g_menuBlurDx11->Prepare(backBuffer);
            }

            if (blurReady)
                MenuCommon::SetBackgroundBlur(g_menuBlurDx11->TextureId(), g_menuBlurDx11->UVScale());
            else
                MenuCommon::SetBackgroundBlur(ImTextureID_Invalid);

            if (MenuOverlayBase::RenderMenu())
            {
                ImGui::Render();

                if (blurReady && MenuCommon::BackgroundBlurUsed())
                    g_menuBlurDx11->Dispatch(g_pd3dDeviceContext, backBuffer);

                g_pd3dDeviceContext->OMSetRenderTargets(1, &g_pd3dRenderTarget, NULL);
                ImGui_ImplDX11_RenderDrawData(ImGui::GetDrawData());
            }

            if (backBuffer != nullptr)
                backBuffer->Release();
        }
    }
}

// Diagnostics only (Lemmylevni 1.4.7 test 13): where the overlay path stopped on the
// last present. Logged when the stage changes (at most 120 lines) and every 10 s, so
// "the FPS overlay does not show" can be told apart: not reached, not inited, drawn.
namespace overlay_diag
{
static std::mutex mutex;
static std::string last;
static double lastMs = 0.0;
static unsigned lines = 0;
static unsigned long long presents = 0, drawn = 0;
static void Note(const char* stage, IDXGISwapChain* chain)
{
    std::lock_guard lock(mutex);
    ++presents;
    if (std::string_view(stage).starts_with("drawn"))
        ++drawn;
    const double now = Util::MillisecondsNow();
    const auto& state = State::Instance();
    const std::string key = std::format("{} | ShowFps={} menuVisible={} chain={} fgChain={} interop={} fgActive={}", stage,
                                        Config::Instance()->ShowFps.value_or_default(), MenuOverlayBase::IsVisible(),
                                        (void*) chain, (void*) state.currentFGSwapchain,
                                        static_cast<int>(state.swapchainInteropApi),
                                        state.currentFG != nullptr && state.currentFG->IsActive());
    const bool changed = key != last;
    if ((changed && lines < 120) || now - lastMs > 10000.0)
    {
        ++lines;
        lastMs = now;
        last = key;
        LOG_INFO("Overlay diag: {} (presents {}, drawn {})", key, presents, drawn);
    }
}
struct Exit;
static thread_local Exit* current = nullptr;
struct Exit
{
    const char* stage;
    IDXGISwapChain* chain;
    Exit(const char* first, IDXGISwapChain* swapChain) : stage(first), chain(swapChain) { current = this; }
    ~Exit()
    {
        current = nullptr;
        Note(stage, chain);
    }
    Exit(const Exit&) = delete;
    Exit& operator=(const Exit&) = delete;
};
static void Mark(const char* stage)
{
    if (current)
        current->stage = stage;
}
} // namespace overlay_diag

static void RenderImGui_DX12(IDXGISwapChain* pSwapChainPlain)
{
    if (State::Instance().isShuttingDown)
        return;

    // Do not let initialization, ImGui upload buffers or blur Prepare mutate
    // resources still referenced by a submission whose Signal failed.
    if (!FinishDeferredMenuCleanup())
        return;

    bool drawMenu = false;
    IDXGISwapChain3* pSwapChain = nullptr;

    do
    {
        if (pSwapChainPlain->QueryInterface(IID_PPV_ARGS(&pSwapChain)) != S_OK || pSwapChain == nullptr)
            return;

        if (!MenuOverlayBase::IsInited())
            break;

        // Draw only when menu activated
        // if (!MenuOverlayBase::IsVisible())
        //    break;

        if (!_dx12Device || currentSCCommandQueue == nullptr || g_pd3dCommandQueue == nullptr ||
            g_pd3dDeviceParam == nullptr)
            break;

        drawMenu = true;

    } while (false);

    if (!drawMenu)
    {
        overlay_diag::Mark("dx12: menu not inited or no device/queue captured");
        MenuOverlayBase::HideMenu();
        auto releaseResult = pSwapChain->Release();
        return;
    }

    LOG_FUNC();

    // Get device from swapchain
    ID3D12Device* device = g_pd3dDeviceParam;

    ImGuiIO& io = ImGui::GetIO();
    (void) io;
    io.BackendFlags |= ImGuiBackendFlags_RendererHasTextures;

    // Generate ImGui resources
    if (!io.BackendRendererUserData && currentSCCommandQueue != nullptr)
    {
        overlay_diag::Mark("dx12: creating ImGui renderer (failed if this stays)");
        LOG_DEBUG("ImGui::GetIO().BackendRendererUserData == nullptr");

        HRESULT result;

        {
            D3D12_DESCRIPTOR_HEAP_DESC desc = {};
            desc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
            desc.NumDescriptors = NUM_BACK_BUFFERS;
            desc.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
            desc.NodeMask = 1;

            {
                ScopedSkipHeapCapture skipHeapCapture {};
                result = device->CreateDescriptorHeap(&desc, IID_PPV_ARGS(&g_pd3dRtvDescHeap));
            }

            if (result != S_OK)
            {
                LOG_ERROR("CreateDescriptorHeap(g_pd3dRtvDescHeap): {0:X}", (unsigned long) result);
                MenuOverlayBase::HideMenu();
                CleanupRenderTargetDx12(true);
                pSwapChain->Release();
                return;
            }

            SIZE_T rtvDescriptorSize = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
            D3D12_CPU_DESCRIPTOR_HANDLE rtvHandle = g_pd3dRtvDescHeap->GetCPUDescriptorHandleForHeapStart();

            for (UINT i = 0; i < NUM_BACK_BUFFERS; ++i)
            {
                g_mainRenderTargetDescriptor[i] = rtvHandle;
                rtvHandle.ptr += rtvDescriptorSize;
            }
        }

        {
            D3D12_DESCRIPTOR_HEAP_DESC desc = {};
            desc.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
            desc.NumDescriptors = SRV_HEAP_SIZE;
            desc.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;

            {
                ScopedSkipHeapCapture skipHeapCapture {};
                result = device->CreateDescriptorHeap(&desc, IID_PPV_ARGS(&g_pd3dSrvDescHeap));
            }

            if (result != S_OK)
            {
                LOG_ERROR("CreateDescriptorHeap(g_pd3dSrvDescHeap): {0:X}", (unsigned long) result);
                MenuOverlayBase::HideMenu();
                CleanupRenderTargetDx12(true);
                pSwapChain->Release();
                return;
            }

            g_pd3dSrvDescHeapAlloc.Create(device, g_pd3dSrvDescHeap);
        }

        for (UINT i = 0; i < NUM_BACK_BUFFERS; ++i)
        {
            result =
                device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&g_commandAllocators[i]));

            if (result != S_OK)
            {
                LOG_ERROR("CreateCommandAllocator[{0}]: {1:X}", i, (unsigned long) result);
                MenuOverlayBase::HideMenu();
                CleanupRenderTargetDx12(true);
                pSwapChain->Release();
                return;
            }
        }

        result = device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, g_commandAllocators[0], NULL,
                                           IID_PPV_ARGS(&g_pd3dCommandList));
        if (result != S_OK)
        {
            LOG_ERROR("CreateCommandList: {0:X}", (unsigned long) result);
            MenuOverlayBase::HideMenu();
            CleanupRenderTargetDx12(true);
            pSwapChain->Release();
            return;
        }

        result = g_pd3dCommandList->Close();
        if (result != S_OK)
        {
            LOG_ERROR("g_pd3dCommandList->Close: {0:X}", (unsigned long) result);
            MenuOverlayBase::HideMenu();
            CleanupRenderTargetDx12(true);
            pSwapChain->Release();
            return;
        }

        result = device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&g_menuFence));
        g_menuFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
        if (result != S_OK || g_menuFenceEvent == nullptr)
        {
            LOG_ERROR("CreateFence: {0:X}, event: {1:X}", (unsigned long) result, (size_t) g_menuFenceEvent);
            MenuOverlayBase::HideMenu();
            CleanupRenderTargetDx12(true);
            pSwapChain->Release();
            return;
        }

        g_menuFence->SetName(L"MenuFence");
        g_menuFenceValue = 0;
        g_menuLastSubmittedValue = 0;
        memset(g_allocatorFenceValues, 0, sizeof(g_allocatorFenceValues));
        g_menuSlot = 0;

        DXGI_SWAP_CHAIN_DESC scDesc;
        pSwapChain->GetDesc(&scDesc);

        ImGui_ImplDX12_InitInfo initInfo {};
        initInfo.Device = device;
        initInfo.CommandQueue = g_pd3dCommandQueue;
        initInfo.NumFramesInFlight = NUM_BACK_BUFFERS;
        initInfo.RTVFormat = scDesc.BufferDesc.Format;
        initInfo.DSVFormat = DXGI_FORMAT_UNKNOWN;
        initInfo.SrvDescriptorHeap = g_pd3dSrvDescHeap;
        initInfo.SrvDescriptorAllocFn = [](ImGui_ImplDX12_InitInfo*, D3D12_CPU_DESCRIPTOR_HANDLE* out_cpu_handle,
                                           D3D12_GPU_DESCRIPTOR_HANDLE* out_gpu_handle)
        { return g_pd3dSrvDescHeapAlloc.Alloc(out_cpu_handle, out_gpu_handle); };
        initInfo.SrvDescriptorFreeFn =
            [](ImGui_ImplDX12_InitInfo*, D3D12_CPU_DESCRIPTOR_HANDLE cpu_handle, D3D12_GPU_DESCRIPTOR_HANDLE gpu_handle)
        { return g_pd3dSrvDescHeapAlloc.Free(cpu_handle, gpu_handle); };

        ImGui_ImplDX12_Init(&initInfo);

        pSwapChain->Release();
        return;
    }

    if (_isInited && currentSCCommandQueue != nullptr)
    {
        // Generate render targets
        if (!g_mainRenderTargetResource[0])
        {
            overlay_diag::Mark("dx12: creating back-buffer render targets (failed if this stays)");
            CreateRenderTargetDx12(device, pSwapChain);
            pSwapChain->Release();
            return;
        }

        // If everything is ready render the frame
        if (ImGui::GetCurrentContext() && g_mainRenderTargetResource[0])
        {
            _showRenderImGuiDebugOnce = true;

            UINT backBufferIdx = pSwapChain->GetCurrentBackBufferIndex();

            if (backBufferIdx >= NUM_BACK_BUFFERS || !g_mainRenderTargetResource[backBufferIdx])
            {
                pSwapChain->Release();
                return;
            }

            ImGui_ImplDX12_NewFrame();

            // Blur textures are only created once the menu is opened, menu decides if they are used
            bool blurReady = false;
            if (g_menuBlur || MenuOverlayBase::IsVisible())
            {
                if (!g_menuBlur)
                    g_menuBlur = std::make_unique<MenuBlur_Dx12>("MenuBlur", device, &g_pd3dSrvDescHeapAlloc);

                blurReady = g_menuBlur->Prepare(g_mainRenderTargetResource[backBufferIdx]);
            }

            if (blurReady)
                MenuCommon::SetBackgroundBlur(g_menuBlur->TextureId(), g_menuBlur->UVScale());
            else
                MenuCommon::SetBackgroundBlur(ImTextureID_Invalid);

            overlay_diag::Mark("dx12: RenderMenu started no ImGui frame (nothing to draw)");
            if (MenuOverlayBase::RenderMenu())
            {
                overlay_diag::Mark("dx12: ImGui frame built, submission failed (see errors)");
                ImGui::Render();

                const bool blurMenu = blurReady && MenuCommon::BackgroundBlurUsed();
                ID3D12CommandAllocator* commandAllocator = g_commandAllocators[g_menuSlot];

                // Previous command list recorded with this allocator might still be executing
                const UINT64 waitValue = g_allocatorFenceValues[g_menuSlot];
                const HRESULT waited = WaitForMenuFence(waitValue, true);
                if (FAILED(waited))
                {
                    LOG_ERROR("Menu fence wait failed: {:X}", (unsigned long) waited);
                    pSwapChain->Release();
                    return;
                }

                auto result = commandAllocator->Reset();
                if (result != S_OK)
                {
                    LOG_ERROR("commandAllocator->Reset: {0:X}", (unsigned long) result);
                    CleanupRenderTargetDx12(false);
                    pSwapChain->Release();
                    return;
                }

                D3D12_RESOURCE_BARRIER barrier = {};
                barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
                barrier.Flags = D3D12_RESOURCE_BARRIER_FLAG_NONE;
                barrier.Transition.pResource = g_mainRenderTargetResource[backBufferIdx];
                barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
                barrier.Transition.StateBefore = D3D12_RESOURCE_STATE_PRESENT;
                barrier.Transition.StateAfter = D3D12_RESOURCE_STATE_RENDER_TARGET;

                result = g_pd3dCommandList->Reset(commandAllocator, nullptr);
                if (result != S_OK)
                {
                    LOG_ERROR("g_pd3dCommandList->Reset: {0:X}", (unsigned long) result);
                    pSwapChain->Release();
                    return;
                }

                auto& uses = FrameLifecycle::Dx12::Uses();
                const auto recording = reinterpret_cast<std::uintptr_t>(g_pd3dCommandList);
                const auto generation = uses.Generation(recording);
                if (!generation || !uses.KeepBatch(recording, generation,
                        {g_mainRenderTargetResource[backBufferIdx], g_pd3dRtvDescHeap, g_pd3dSrvDescHeap,
                         commandAllocator}))
                {
                    g_pd3dCommandList->Close();
                    overlay_diag::Mark("dx12: menu recording ownership unavailable");
                    pSwapChain->Release();
                    return;
                }

                if (blurMenu)
                {
                    barrier.Transition.StateAfter = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
                    g_pd3dCommandList->ResourceBarrier(1, &barrier);

                    if (!g_menuBlur->Dispatch(g_pd3dCommandList, g_mainRenderTargetResource[backBufferIdx], g_menuSlot))
                    {
                        // This list was never submitted. Discard the frame's
                        // menu commands instead of sampling stale blur output.
                        g_pd3dCommandList->Close();
                        overlay_diag::Mark("dx12: menu blur recording declined");
                        pSwapChain->Release();
                        return;
                    }

                    barrier.Transition.StateBefore = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
                    barrier.Transition.StateAfter = D3D12_RESOURCE_STATE_RENDER_TARGET;
                }

                g_pd3dCommandList->ResourceBarrier(1, &barrier);
                g_pd3dCommandList->OMSetRenderTargets(1, &g_mainRenderTargetDescriptor[backBufferIdx], FALSE, NULL);
                g_pd3dCommandList->SetDescriptorHeaps(1, &g_pd3dSrvDescHeap);

                ImGui_ImplDX12_RenderDrawData(ImGui::GetDrawData(), g_pd3dCommandList);

                barrier.Transition.StateBefore = D3D12_RESOURCE_STATE_RENDER_TARGET;
                barrier.Transition.StateAfter = D3D12_RESOURCE_STATE_PRESENT;
                g_pd3dCommandList->ResourceBarrier(1, &barrier);

                result = g_pd3dCommandList->Close();
                if (result != S_OK)
                {
                    LOG_ERROR("g_pd3dCommandList->Close: {0:X}", (unsigned long) result);
                    CleanupRenderTargetDx12(true);
                    pSwapChain->Release();
                    return;
                }

                ID3D12CommandList* ppCommandLists[] = { g_pd3dCommandList };
                g_pd3dCommandQueue->ExecuteCommandLists(1, ppCommandLists);
                overlay_diag::Mark(g_pd3dCommandQueue == currentSCCommandQueue
                                       ? "drawn (D3D12, on this present's queue)"
                                       : "drawn (D3D12, on a different queue than this present's)");

                if (g_menuFence != nullptr)
                {
                    result = g_pd3dCommandQueue->Signal(g_menuFence, ++g_menuFenceValue);

                    if (result == S_OK)
                    {
                        g_allocatorFenceValues[g_menuSlot] = g_menuFenceValue;
                        g_menuLastSubmittedValue = g_menuFenceValue;
                    }
                    else
                    {
                        LOG_ERROR("Menu fence Signal: {:X}; suspending overlay until queue retirement",
                                  (unsigned long) result);
                        g_menuUntrackedQueue = g_pd3dCommandQueue;
                        g_menuUntrackedQueue->AddRef();
                    }
                }

                g_menuSlot = (g_menuSlot + 1) % NUM_BACK_BUFFERS;
            }
        }
        else
        {
            overlay_diag::Mark("dx12: no ImGui context or render target");
            if (_showRenderImGuiDebugOnce)
                LOG_INFO("!(ImGui::GetCurrentContext() && currentSCCommandQueue && g_mainRenderTargetResource[0])");

            MenuOverlayBase::HideMenu();
            _showRenderImGuiDebugOnce = false;
        }
    }

    pSwapChain->Release();
}

ID3D12GraphicsCommandList* MenuOverlayDx::MenuCommandList() { return g_pd3dCommandList; }

static HRESULT PrepareMenuRendererChange(ID3D12CommandQueue* queue, ID3D12Device* device, HWND hWnd, IUnknown* source)
{
    if (State::Instance().isShuttingDown)
        return DXGI_ERROR_WAS_STILL_DRAWING;

    if (g_pd3dCommandQueue == nullptr && g_pd3dDeviceParam == nullptr)
        return S_OK;
    if (g_pd3dCommandQueue == queue && g_pd3dDeviceParam == device && MenuOverlayBase::Handle() == hWnd &&
        g_menuGeneration && g_menuGeneration->source == source)
        return S_OK;

    // The old backend must be retired and destroyed while its context and owner
    // queue are still intact. A new queue must never signal this generation's fence.
    const HRESULT prepared = PrepareMenuCleanup(true, true);
    if (FAILED(prepared))
        return prepared;
    return CleanupRenderTargetDx12(true);
}

HRESULT MenuOverlayDx::PrepareRenderTargetCleanup(bool clearQueue)
{
    // All submitted menu work must retire before resize/FG state changes.
    // Explicit cleanup waits at most 2 s; unchanged-generation Present only polls.
    std::unique_lock recoveryLock(_overlayMutex);
    return PrepareMenuCleanup(clearQueue, true);
}

HRESULT MenuOverlayDx::CleanupRenderTarget(bool clearQueue, HWND hWnd)
{
    LOG_FUNC();

    const HRESULT prepared = PrepareRenderTargetCleanup(clearQueue);
    if (FAILED(prepared))
        return prepared;
    clearQueue |= g_menuCleanupClearQueue;

    if (clearQueue)
        AmdPresentExperimental::BeforeResize();

    auto fg = State::Instance().currentFG;
    if (fg != nullptr && fg->FrameGenerationContext() != nullptr && fg->IsActive())
    {
        State::Instance().fgChanged = true;
        fg->UpdateTarget();
        fg->Deactivate();
    }

    std::unique_lock lock(_overlayMutex);
    if (_dx11Device)
    {
        CleanupRenderTargetDx11(false);
        return S_OK;
    }

    return CleanupRenderTargetDx12(clearQueue);
}

HRESULT MenuOverlayDx::CaptureRenderTargetGeneration(IUnknown* nativeOwner,
                                                      std::shared_ptr<RenderTargetGeneration>& generation)
{
    std::unique_lock lock(_overlayMutex);
    generation.reset();
    if (!nativeOwner) return E_POINTER;
    generation = g_menuGeneration && g_menuGeneration->source == nativeOwner ? g_menuGeneration : nullptr;
    return S_OK;
}

HRESULT MenuOverlayDx::CleanupRenderTargetGeneration(const std::shared_ptr<RenderTargetGeneration>& generation)
{
    std::unique_lock lock(_overlayMutex);
    if (!generation || generation->retired) return S_OK;
    // Mismatch alone is not retirement evidence. Only the backend cleanup can
    // set retired, and a replacement cannot bind until that cleanup succeeded.
    if (generation != g_menuGeneration) return DXGI_ERROR_WAS_STILL_DRAWING;
    const auto prepared = PrepareMenuCleanup(true, true);
    if (FAILED(prepared)) return prepared;
    HRESULT result = S_OK;
    if (_dx11Device)
        CleanupRenderTargetDx11(false);
    else
        result = CleanupRenderTargetDx12(true);
    // Shutdown/partial cleanup may return without surrendering its resources.
    return SUCCEEDED(result) && !generation->retired ? DXGI_ERROR_WAS_STILL_DRAWING : result;
}

void MenuOverlayDx::HoldForResize(bool hold) { _heldForResize = hold; }

void MenuOverlayDx::Present(IDXGISwapChain* pSwapChain, UINT SyncInterval, UINT Flags,
                            const DXGI_PRESENT_PARAMETERS* pPresentParameters, IUnknown* pDevice, HWND hWnd, bool isUWP,
                            IUnknown* nativeOwner, ID3D12Resource* sceneDepth)
{
    // D3D10: the frame crosses to OptiScaler's own D3D11 device, NR and the menu run there, and it comes back. Only
    // with NR without upscaling on; otherwise OptiScaler leaves a D3D10 game's frames alone, as before.
    Microsoft::WRL::ComPtr<ID3D10Device> device10;
    if (!_dx10Target && pDevice && SUCCEEDED(pDevice->QueryInterface(IID_PPV_ARGS(&device10))))
    {
        if (Flags & DXGI_PRESENT_TEST)
            return;
        if ((!DlssNr::Backend::PresentWorkRequested() && !MenuOverlayBase::IsVisible()) || (hWnd && IsIconic(hWnd)))
        {
            AmdPresentExperimental::Bypass(pSwapChain);
            return;
        }
        ID3D11Device* device11 = nullptr;
        ID3D11Texture2D* frame = AmdPresentExperimental::Begin10(pSwapChain, device10.Get(), &device11);
        if (!frame)
        {
            AmdPresentExperimental::Bypass(pSwapChain);
            return;
        }
        if (DlssNr::Backend::PresentWorkRequested() && !State::Instance().currentFeature &&
            DlssNr::Backend::PresentRuntimeSupported())
        {
            auto settings = DlssNr::AmdBridge::SettingsFromConfig(*Config::Instance(),
                                                                  Config::Instance()->AmdNrScale.value_or_default());
            settings.spinDraw = 0;
            AmdPresentExperimental::RenderTexture11(frame, device11, Util::DllPath().parent_path(), settings,
                                                     false, DlssNr::LegacyFrame::SwapchainSource(pSwapChain));
        }
        else
            AmdPresentExperimental::Bypass(pSwapChain);
        _dx10Target = frame;
        Present(pSwapChain, SyncInterval, Flags, pPresentParameters, device11, hWnd, isUWP, nativeOwner);
        _dx10Target = nullptr;
        AmdPresentExperimental::End10();
        return;
    }

    // Through the D3D11 bridge, Dx11wDx12SC runs NR before XeFG; the swapchain XeFG presents to is not a second
    // target. On native D3D12 with a frame generation swapchain this is the swapchain frame generation presents
    // its output to; FinalImageFrameGen has already run NR on the game's frame. D3D9 runs NR in its own bridge.
    const bool fgPresents = State::Instance().swapchainInteropApi == SwapchainInteropApi::None &&
                            State::Instance().currentFGSwapchain != nullptr;
    if (fgPresents && !(Flags & DXGI_PRESENT_TEST) && AmdPresentExperimental::IsTarget())
    {
        const double now = Util::MillisecondsNow();
        const double last = _fgLastOutputMs.exchange(now);
        if (last > 0 && now - last > _fgLongestGapMs)
            _fgLongestGapMs = now - last;
        _fgOutputPresents++;
    }
    bool attemptedOwnedRender = false;
    if (!_dx10Target && AmdPresentExperimental::IsTarget() &&
        (DlssNr::Backend::PresentWorkRequested() || native::motion_debug::Selected()>=0) &&
        !State::Instance().currentFeature && !fgPresents &&
        State::Instance().swapchainInteropApi != SwapchainInteropApi::Dx9wDx12 &&
        !(State::Instance().activeFgOutput == FGOutput::XeFG && State::Instance().currentFGSwapchain == pSwapChain &&
          !FGHooks::IsDx12InteropPresentSC(pSwapChain)) &&
        !(State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 &&
          !FGHooks::IsDx12InteropPresentSC(pSwapChain)) &&
        (!State::Instance().currentFG || !State::Instance().currentFG->IsActive() ||
         State::Instance().currentFG->IsPaused()) &&
        DlssNr::Backend::PresentRuntimeSupported() &&
        !(Flags & DXGI_PRESENT_TEST) && pDevice &&
        (!hWnd || !IsIconic(hWnd)))
    {
        Microsoft::WRL::ComPtr<ID3D12CommandQueue> queue;
        if (SUCCEEDED(pDevice->QueryInterface(IID_PPV_ARGS(&queue))))
        {
            auto settings = DlssNr::AmdBridge::SettingsFromConfig(
                *Config::Instance(), Config::Instance()->AmdNrScale.value_or_default());
            settings.spinDraw = 0;
            attemptedOwnedRender = true;
            // This branch excludes FG output presents and an active FG consumer.
            // Its source frame is directly presented even if XeFG stays configured.
            AmdPresentExperimental::Render(pSwapChain, queue.Get(), Util::DllPath().parent_path(), settings,
                                           nullptr, DlssNr::Backend::PresentWorkRequested(), false,
                                           DlssNr::LegacyFrame::FrameUse::WithoutFG, sceneDepth);
        }
        else
        {
            Microsoft::WRL::ComPtr<ID3D11Device> device11;
            if (DlssNr::Backend::PresentWorkRequested() && SUCCEEDED(pDevice->QueryInterface(IID_PPV_ARGS(&device11))))
            {
                auto settings = DlssNr::AmdBridge::SettingsFromConfig(
                    *Config::Instance(), Config::Instance()->AmdNrScale.value_or_default());
                settings.spinDraw = 0;
                attemptedOwnedRender = true;
                AmdPresentExperimental::Render11(pSwapChain, device11.Get(), Util::DllPath().parent_path(), settings);
            }
        }
    }

    // TEST probes are not frames. Real skipped presents invalidate only the
    // existing owner of this source, including pending history retired later.
    // Lemmylevni: through the D3D11 bridge Dx11wDx12SC renders this swapchain's source itself, before it presents;
    // it is not a skipped frame. A bypass here marked the guides for reset on every frame, so the motion flow was
    // rebuilt each frame (never warmed up, ~50 ms of CPU per frame, frame generation without guides).
    const auto interop = State::Instance().swapchainInteropApi;
    const bool bridgeOwnedSource = interop == SwapchainInteropApi::Dx9wDx12 ||
        (interop == SwapchainInteropApi::Dx11wDx12 && !FGHooks::IsDx12InteropPresentSC(pSwapChain));
    if (!_dx10Target && !attemptedOwnedRender && !fgPresents && !bridgeOwnedSource && !(Flags & DXGI_PRESENT_TEST))
        AmdPresentExperimental::Bypass(pSwapChain);

    // The frame as it goes to the screen, NR included, before OptiScaler's overlay is drawn on it. With frame
    // generation this is the swapchain frame generation presents to, so a generated frame can be the one saved.
    if (!(Flags & DXGI_PRESENT_TEST) && pDevice)
        Screenshot::Dxgi(pSwapChain, pDevice, _dx10Target);

    // Optional menu work can wait on its mutex or renderer resources.
    if (Flags & DXGI_PRESENT_DO_NOT_WAIT)
        return;

    overlay_diag::Exit overlayStage { "OverlayMenu off: MenuOverlayBase::Present only", pSwapChain };
    if (!Config::Instance()->OverlayMenu.value_or_default())
    {
        MenuOverlayBase::Present();
        return;
    }
    overlayStage.stage = "stopped: Vulkan overlay owns ImGui";

    // MenuOverlayVk holds io.BackendRendererUserData, so ImGui_ImplDX11/DX12 would run against its
    // data. MenuOverlayVk stands down for vkd3d-proton D3D12 swapchains; this covers the reverse
    // order, where it claimed the backend first.
    if (State::Instance().menuOverlayIsVulkan)
        return;

    // The actual interface may be a Present1 tear-off. Never derive ownership
    // from that address; all entry points must supply the retained native key.
    overlayStage.stage = "stopped: no native owner key for this present";
    if (!nativeOwner) return;
    overlayStage.stage = "stopped: held for resize";
    std::unique_lock lock(_overlayMutex);
    if (AmdPresentExperimental::IsTarget() && _heldForResize)
        return;

    // Gate device/queue capture and HWND reinitialization too: they must not
    // overwrite or shut down a renderer whose submitted work is quarantined.
    overlayStage.stage = "stopped: shutting down or deferred menu cleanup pending";
    if (State::Instance().isShuttingDown)
        return;
    if (!FinishDeferredMenuCleanup())
        return;
    overlayStage.stage = "stopped: present device is neither D3D11 nor a D3D12 queue";

    LOG_DEBUG("");

    ID3D12CommandQueue* cq = nullptr;
    ID3D11Device* device = nullptr;
    ID3D12Device* device12 = nullptr;
    IUnknown* candidateQueue = nullptr;

    // Discover locally: changing the captured queue or HWND first would lose the
    // old generation's completion timeline and backend context.
    if (pDevice->QueryInterface(IID_PPV_ARGS(&device)) == S_OK)
    {
        if (!_dx11Device)
            LOG_DEBUG("D3D11Device captured");
    }
    else if (pDevice->QueryInterface(IID_PPV_ARGS(&cq)) == S_OK)
    {
        if (!_dx12Device)
            LOG_DEBUG("D3D12CommandQueue captured");

        // pDevice can be another interface on the same COM object (Optimus).
        if (!CheckForRealObject(__FUNCTION__, cq, &candidateQueue))
        {
            candidateQueue = cq;
            candidateQueue->AddRef();
        }

        if (((ID3D12CommandQueue*) candidateQueue)->GetDevice(IID_PPV_ARGS(&device12)) == S_OK)
        {
            if (!_dx12Device)
                LOG_DEBUG("D3D12Device captured");
        }
    }

    if (device == nullptr && device12 == nullptr)
    {
        SAFE_RELEASE(candidateQueue);
        SAFE_RELEASE(cq);
        return;
    }

    overlayStage.stage = "stopped: renderer change refused (previous menu work not retired)";
    const HRESULT rendererChange = PrepareMenuRendererChange(
        device12 != nullptr ? (ID3D12CommandQueue*) candidateQueue : nullptr, device12, hWnd, nativeOwner);
    if (FAILED(rendererChange))
    {
        SAFE_RELEASE(candidateQueue);
        SAFE_RELEASE(cq);
        SAFE_RELEASE(device);
        SAFE_RELEASE(device12);
        return;
    }

    if (_dx11Device && (device12 != nullptr || g_pd3dDevice != device || MenuOverlayBase::Handle() != hWnd ||
                        (g_menuGeneration && g_menuGeneration->source != nativeOwner)))
    {
        if (MenuOverlayBase::IsInited() && ImGui::GetCurrentContext() && ImGui::GetIO().BackendRendererUserData)
            ImGui_ImplDX11_Shutdown(false);
        CleanupRenderTargetDx11(true);
    }

    _dx11Device = device != nullptr;
    _dx12Device = device12 != nullptr;
    if (_dx12Device)
    {
        _dx12Device = true;
        currentSCCommandQueue = candidateQueue;
    }

    // Process window handle changed, update base
    if (MenuOverlayBase::Handle() != hWnd)
    {
        LOG_DEBUG("Handle changed {:X} -> {:X}", (size_t) MenuOverlayBase::Handle(), (size_t) hWnd);

        if (MenuOverlayBase::IsInited())
            MenuOverlayBase::Shutdown();

        MenuOverlayBase::Init(hWnd, isUWP);

        _isInited = false;
    }

    overlayStage.stage = "stopped: menu generation could not be bound (init)";
    // Init
    if (!_isInited)
    {
        if (_dx11Device)
        {
            CleanupRenderTargetDx11(false);

            if (FAILED(BindMenuGeneration(nativeOwner)))
            {
                SAFE_RELEASE(candidateQueue);
                SAFE_RELEASE(cq);
                SAFE_RELEASE(device);
                SAFE_RELEASE(device12);
                return;
            }

            g_pd3dDevice = device;

            CreateRenderTargetDx11(pSwapChain);
            MenuOverlayBase::Dx11Ready();
            _isInited = true;
        }
        else if (_dx12Device && (g_pd3dDeviceParam != nullptr || device12 != nullptr))
        {
            const HRESULT cleaned = CleanupRenderTargetDx12(true);
            if (FAILED(cleaned))
            {
                SAFE_RELEASE(candidateQueue);
                SAFE_RELEASE(cq);
                SAFE_RELEASE(device);
                SAFE_RELEASE(device12);
                return;
            }

            if (FAILED(BindMenuGeneration(nativeOwner)))
            {
                SAFE_RELEASE(candidateQueue);
                SAFE_RELEASE(cq);
                SAFE_RELEASE(device);
                SAFE_RELEASE(device12);
                return;
            }

            g_pd3dCommandQueue = (ID3D12CommandQueue*) candidateQueue;
            g_pd3dCommandQueue->AddRef();
            g_pd3dDeviceParam = device12;
            g_pd3dDeviceParam->AddRef();
            currentSCCommandQueue = candidateQueue;

            MenuOverlayBase::Dx12Ready();
            _dx12Device = true;
            _isInited = true;
        }
    }

    {
        ScopedSkipHeapCapture skipHeapCapture {};

        // Render menu
        overlayStage.stage = _dx11Device ? "reached RenderImGui_DX11" : _dx12Device ? "reached RenderImGui_DX12"
                                                                                  : "no renderer selected";
        if (_dx11Device)
            RenderImGui_DX11(pSwapChain);
        else if (_dx12Device)
            RenderImGui_DX12(pSwapChain);
    }

    // The same frame again with the menu drawn on it, when the screenshot asked for that copy: the D3D11 draw and
    // the D3D12 list are in, the real present not yet.
    if (!(Flags & DXGI_PRESENT_TEST))
        Screenshot::DxgiMenu(pSwapChain, pDevice, _dx10Target);

    // release used objects
    SAFE_RELEASE(candidateQueue);
    if (cq != nullptr)
        cq->Release();

    if (device != nullptr)
        device->Release();

    if (device12 != nullptr)
        device12->Release();
}

void MenuOverlayDx::FinalImageFrameGen(IDXGISwapChain* fgSwapChain, IFGFeature* sourceLease)
{
    auto& state = State::Instance();
    const auto& config = *Config::Instance();
    auto fg = state.currentFG;

    // The game's queue: XeFG runs its interpolation there too, so NR, the guides and XeFG are ordered
    // by the queue itself.
    if (state.swapchainInteropApi != SwapchainInteropApi::None || !state.currentFGSwapchain)
        return;
    if (fgSwapChain != state.currentFGSwapchain)
    {
        const auto source = DlssNr::LegacyFrame::SwapchainSource(fgSwapChain);
        if (!source.identity || source != DlssNr::LegacyFrame::SwapchainSource(state.currentFGSwapchain))
            return;
    }
    // This is a real native outer source entry (TEST/lower/foreign calls were excluded by FG hooks).
    auto* cutOwner = state.activeFgOutput==FGOutput::XeFG && state.activeFgInput==FGInput::Upscaler &&
        !state.currentFeature && AmdPresentExperimental::IsTarget() ? dynamic_cast<XeFG_Dx12*>(fg) : nullptr;
    const auto cutSource=DlssNr::LegacyFrame::SwapchainSource(fgSwapChain);
    const auto cutWitness=cutOwner?cutOwner->QualifyPresentSource(fgSwapChain):XeFG_Dx12::PresentSource{};
    const auto sourceAttempt=cutOwner?cutOwner->BeginFinalImageSource(cutWitness,cutSource):0;
    // Every early real-only exit rejects current admission, never reuses a prior ring slot.
    struct FinalImageAdmissionGuard {
        XeFG_Dx12* owner;bool handed=false;
        ~FinalImageAdmissionGuard(){if(owner && !handed)owner->SkipPresentAdmission();}
    } admissionGuard{cutOwner};
    if (!AmdPresentExperimental::IsTarget() ||
        state.currentFeature || fg == nullptr || fg->GetCommandQueue() == nullptr ||
        !DlssNr::Backend::PresentRuntimeSupported())
    {
        // The native owner was qualified above. Its next eligible frame must start a fresh sampling session.
        Dx12SceneDepth::Tracker::Instance().Present(nullptr, 0, 0, false, false);
        AmdPresentExperimental::Bypass(fgSwapChain);
        return;
    }

    auto queue = fg->GetCommandQueue();
    DXGI_SWAP_CHAIN_DESC desc {};
    fgSwapChain->GetDesc(&desc);
    // No NR while the window is minimized, as without frame generation; XeFG keeps its guides.
    const bool neural = DlssNr::Backend::PresentWorkRequested() && !(desc.OutputWindow && IsIconic(desc.OutputWindow));
    const bool fgEnabled = config.FGEnabled.value_or_default();
    const bool dlssg = state.activeFgOutput == FGOutput::DLSSG;
    const char* providerName = !dlssg ? "XeFG" : state.activeFgNvngx == FGNvngxReplacement::Daniel ? "Daniel MFG" :
        state.activeFgNvngx == FGNvngxReplacement::Custom && state.activeFgNvngxCustom == "Apex Neural Rendering FG" ?
        "ANR" : "DLSSG";
    const bool xefg = (state.activeFgOutput == FGOutput::XeFG || dlssg) && state.activeFgInput == FGInput::Upscaler;
    AmdPresentExperimental::Guides guides;
    bool ready = false;

    // With NR off XeFG still gets the optical-flow guides. They are made only while XeFG takes them.
    // is disabled. Its guides still retire on this queue; disabled XeFG consumes none.
    const bool wantGuides = xefg && fgEnabled;
    if (neural || wantGuides || (native::motion_debug::Selected()>=0 && !state.slFGInputs.modernRoute()))
    {
        auto settings = DlssNr::AmdBridge::SettingsFromConfig(config, config.AmdNrScale.value_or_default());
        settings.spinDraw = 0;
        // Lemmylevni 1.3.1: the game's own depth for the guides, found in its command lists (Dx12SceneDepth.h).
        const bool depthRequested=wantGuides && config.SceneDepth.value_or_default();
        const bool nativeDepth=depthRequested && (Dx12SceneDepth::NativeQueue(queue) ||
            DlssNr::AmdBridge::EnsureSubmissionHook(queue,true));
        auto sceneDepth = Dx12SceneDepth::Tracker::Instance().Present(
            queue, desc.BufferDesc.Width, desc.BufferDesc.Height, config.FGXeFGDepthInverted.value_or_default(),
            nativeDepth);
        AmdPresentExperimental::LayerInput layer;
        if(config.NrHudLayers.value_or_default() && state.activeFgInput!=FGInput::Upscaler && state.activeFgOutput==FGOutput::XeFG){
            const auto layerSource=DlssNr::LegacyFrame::SwapchainSource(fgSwapChain);
            auto resource=fg->GetResource(FG_ResourceType::HudlessColor);
            if(resource && resource->nativeGameHudless && resource->nativeHudlessFrame==fg->FrameCount() &&
               resource->nativeHudlessSource==layerSource.identity && resource->nativeHudlessGeneration==layerSource.generation &&
               resource->validity==FG_ResourceValidity::UntilPresent && !resource->waitingExecution &&
               resource->left==0 && resource->top==0 && resource->width==desc.BufferDesc.Width && resource->height==desc.BufferDesc.Height){
                layer.texture=resource->GetResource();layer.state=resource->state;
                Microsoft::WRL::ComPtr<ID3D12Device> d;if(layer.texture && SUCCEEDED(layer.texture->GetDevice(IID_PPV_ARGS(&d)))){
                    const auto source=DlssNr::LegacyFrame::SwapchainSource(fgSwapChain);
                    layer.stamp={reinterpret_cast<std::uintptr_t>(d.Get()),reinterpret_cast<std::uintptr_t>(fg),resource->nativeHudlessGeneration,
                        resource->nativeHudlessFrame,desc.BufferDesc.Width,desc.BufferDesc.Height,static_cast<unsigned>(layer.texture->GetDesc().Format),true};
                    layer.expected=layer.stamp;layer.expected.generation=source.generation;layer.expected.frame=fg->FrameCount();layer.expected.format=static_cast<unsigned>(desc.BufferDesc.Format);
                }
            }
        }
        auto* finalImageLease = AmdPresentExperimental::FinalImageGuideReadScope::Current();
        const bool orderedRequested = config.NrDx12OrderedGuides.value_or_default() && wantGuides;
        ID3D12CommandQueue* fgReadQueue = nullptr;
        const char* orderedFallback = nullptr;
        if (orderedRequested)
        {
            if (sourceLease != fg || !finalImageLease)
                orderedFallback = "source-lease-unavailable";
            else if (!dlssg)
            {
                auto* reader = dynamic_cast<XeFG_Dx12*>(fg);
                fgReadQueue = reader ? reader->GuideReadQueue(fgSwapChain) : nullptr;
                if (!fgReadQueue)
                    orderedFallback = "xefg-reader-unavailable";
            }
            else if (state.activeFgNvngx == FGNvngxReplacement::Daniel)
                orderedFallback = "daniel-out-of-scope";
            else if (config.FGResourceFlip.value_or_default())
                orderedFallback = "resource-flip";
            else if (state.activeFgNvngx != FGNvngxReplacement::Custom ||
                     state.activeFgNvngxCustom != "Apex Neural Rendering FG")
                orderedFallback = "unsupported-dlssg-provider";
            else if (auto* anr = dynamic_cast<DLSSG_Dx12*>(fg))
            {
                if (anr->GuideHoldActive())
                    orderedFallback = "anr-guide-hold";
                else
                    fgReadQueue = queue;
            }
            else
                orderedFallback = "unsupported-dlssg-provider";
            if (fgReadQueue && fgReadQueue != queue)
            {
                fgReadQueue = nullptr;
                orderedFallback = "queue-mismatch";
            }
        }
        const bool ordered = fgReadQueue != nullptr;
        ready = AmdPresentExperimental::Render(fgSwapChain, queue, Util::DllPath().parent_path(), settings,
                                               wantGuides ? &guides : nullptr, neural, ordered,
                                               DlssNr::LegacyFrame::FrameUse::Automatic, nullptr, &layer,false,&sceneDepth,
                                               FrameLifecycle::FrameIdentity{}, nullptr, fgReadQueue,
                                               ordered ? finalImageLease : nullptr, false, ordered);
        if (orderedRequested)
        {
            // FinalImageFrameGen runs across different Present threads. The
            // lease is scoped to the call; deduplication is thread-local too.
            static thread_local std::string_view lastOrderedStatus;
            const std::string_view status = ordered ? providerName : orderedFallback;
            if (status != lastOrderedStatus)
            {
                lastOrderedStatus = status;
                if (ordered)
                    LOG_INFO("DX12-ORDERED-1173 on provider={}",providerName);
                else
                    LOG_INFO("DX12-ORDERED-1173 off reason={}",orderedFallback);
            }
        }
    }
    else
    {
        AmdPresentExperimental::Bypass(fgSwapChain);
        Dx12SceneDepth::Tracker::Instance().Present(queue, 0, 0, false, false);
    }

    if (!xefg)
        return;
    // Explicit mutex-off retains NR and original forwarding; never stage or acknowledge FG without ownership.
    if(cutOwner && sourceLease!=fg)return;
    // G3: after persistent guide rejection by an XeFG that never dispatched, this swapchain presents on the
    // existing FG-off path: no StartNewFrame, tagging or EvaluateState (which would Activate again).
    if (Lemmylevni::FinalImageRetire::Skip(Lemmylevni::FinalImageRetire::Route::Dx12, state.currentFGSwapchain,
            dynamic_cast<XeFG_Dx12*>(fg), static_cast<int>(state.activeFgOutput), fgEnabled, state.isShuttingDown))
        return;

    // Native guide diagnostics use the already-published CPU observation. A different
    // source/context/serial is unknown evidence, never this input's rejection.
    // Report at most once per two seconds for this provider, retaining exact
    // reason counts across ready/rejected transitions inside each source epoch.
    static Lemmylevni::Telemetry::NativeGuideDiagnostics guideDiagnostics;
    if (const auto report = guideDiagnostics.Observe(GetTickCount64(), reinterpret_cast<std::uintptr_t>(fg),
            providerName, guides.submittedFrame, guides.attemptedSource, guides.provenance.owner, fgEnabled, ready,
            fgEnabled ? AmdPresentExperimental::GuideSafetyStatus() : AmdPresentExperimental::GuideSafetySnapshot{}))
    {
        using Reason = AmdPresentExperimental::LegacyGuideSafety::Reason;
        const auto& safety = report->safety;
        const auto& counts = safety.counters;
        const auto& frame = guides.submittedFrame;
        LOG_WARN("{} native guide safety: inputs={} ready={} unavailable={} stage={} matched={} reason={} f5={} "
                 "source={}:{} epoch={} serial={} context={} sampleSerial={} ageFrames={} sampleCurrent={} "
                 "observedAgeMs={} clean={} eligible={} resetHistory={} continuityReset={} "
                 "pixels={} invalid={} target={} raw={} confidence={} mask={} lowStructure={} weak={} rejected={} "
                 "unreliable={} repaired={} repairFailed={} guideReset={} bridgeReset={} "
                 "windowReasons unknown={} invalidSource={} completion={} warmup={} invalidStats={} invalidMotion={} "
                 "sceneCut={} lowConfidence={} sourceChanged={} future={} stale={} recovering={} ready={} pending={}",
                 providerName, report->inputs, report->ready, report->unavailable,
                 Lemmylevni::Telemetry::GuideStageName(guides.stage), report->matched, magic_enum::enum_name(safety.reason),
                 report->usingF5, frame.source.identity, frame.source.generation, frame.epoch, frame.serial,
                 guides.provenance.owner, safety.sampleSerial, safety.ageFrames, safety.currentFrame,
                 report->observedAgeMs, safety.cleanSamples, safety.eligible, safety.resetHistory, safety.continuityReset,
                 counts.pixels, counts.invalid, counts.invalidTargetMotion, counts.invalidRawMotion,
                 counts.invalidConfidence, counts.invalidMask, counts.lowStructure, counts.weakEvidence, counts.rejected,
                 counts.unreliable, safety.recovery.repairedOnly, safety.recovery.failedRepair, guides.reset, guides.bridgeReset,
                 report->Count(Reason::Unknown), report->Count(Reason::InvalidSource), report->Count(Reason::UnprovenCompletion),
                 report->Count(Reason::WarmingUp), report->Count(Reason::InvalidStatistics), report->Count(Reason::InvalidMotion),
                 report->Count(Reason::SceneCut), report->Count(Reason::LowConfidence), report->Count(Reason::SourceChanged),
                 report->Count(Reason::FutureSample), report->Count(Reason::Stale), report->Count(Reason::Recovering),
                 report->Count(Reason::Ready), report->Count(Reason::Pending));
    }

    Microsoft::WRL::ComPtr<ID3D12Device> device;
    if (FAILED(queue->GetDevice(IID_PPV_ARGS(&device))))
        return;

    // Valid textures may seed history even if interpolation is unsafe. Keep the
    // provider alive, then reset that frame below; never interpolate stale history
    // merely to avoid a disable/enable transition.
    // Lemmylevni 1.1.8 (OpenNR's policy): withheld guides (late F5 decision, F5 low confidence, a cut, or an export
    // rejected for timing) keep frame generation on with this frame's own textures and an interpolation reset.
    // Only a frame without guide textures takes the Off/pause path below. Render waited for this frame on `queue`
    // (or, ordered, FG reads on that same queue), so the textures are this frame's own work.
    if (!ready && !(guides.lowConfidence && guides.motion && guides.depth) && fgEnabled &&
        guides.resetOnlyMotion && guides.resetOnlyDepth)
    {
        guides.motion = guides.resetOnlyMotion;
        guides.depth = guides.resetOnlyDepth;
        guides.reset = guides.bridgeReset = guides.lowConfidence = true;
        guides.f5LocalConfidence = guides.f5CleanRecovery = false;
        Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::GuideGapReset);
    }
    const bool lowConfidence = !ready && guides.lowConfidence && guides.motion && guides.depth;
    const bool usable = ready || lowConfidence;
    if (!cutOwner)
        fg->FinalImageHistory().Observe(guides.ResetForNativeFg() || !usable || !fgEnabled ||
                                        fg->IsPaused() || !fg->IsActive());

    // Frames without guides are not frame generation frames.
    if (fgEnabled && usable)
    {
        fg->StartNewFrame();
        if (!dlssg)
            fg->SetFrameTimeDelta(_nativeFrameReturn.IntervalFor(cutSource));
    }

    if (!usable && !cutOwner)
    {
        // A new flow engine needs its first colour pair. Keep the provider's
        // allocations while interpolation is verifiably Off; recovery still
        // requires this exact input's accepted tags and constants. Revisit an
        // inactive hold as well, so its existing timeout can retire resources.
        auto* guideOwner = dlssg ? dynamic_cast<DLSSG_Dx12*>(fg) : nullptr;
        if (guideOwner && fgEnabled && config.IsFGEnabled() && !state.fgChanged && !state.isShuttingDown)
            guideOwner->PauseForMissingHostGuides();
        else if (fg->IsActive() || guideOwner)
        {
            const bool evaluateOff = dlssg && state.activeFgNvngx == FGNvngxReplacement::Daniel &&
                                     !fgEnabled && !config.IsFGEnabled() && !state.isShuttingDown && state.currentFGSwapchain;
            if (!evaluateOff)
                fg->Deactivate();
        }
    }

    FG_Constants constants {};
    // Native 1x optical flow is not a pre-dilated display-resolution field.
    if (guides.depthReversed)
        constants.flags |= FG_Flags::InvertedDepth;
    constants.displayWidth = usable ? guides.width : desc.BufferDesc.Width;
    constants.displayHeight = usable ? guides.height : desc.BufferDesc.Height;

    if (usable || fg->FrameGenerationContext() == nullptr || !fgEnabled)
    {
        if (cutOwner && sourceLease == fg)
            cutOwner->EvaluateStateUnderLock(device.Get(), constants);
        else if (auto* dlssgOwner = dynamic_cast<DLSSG_Dx12*>(fg); dlssgOwner && sourceLease == fg)
            dlssgOwner->EvaluateStateUnderLock(device.Get(), constants);
        else
            fg->EvaluateState(device.Get(), constants);
    }

    // Frame generation on and its guides made, but the provider is
    // inactive/paused. This is admission state, not measured display output.
    static ULONGLONG idleSince = 0, idleReported = 0;
    if (fgEnabled && usable && (!fg->IsActive() || fg->IsPaused()))
    {
        const auto now = GetTickCount64();
        if (idleSince == 0)
            idleSince = now;
        if (now - idleSince > 5000 && now - idleReported > 30000)
        {
            idleReported = now;
            LOG_WARN("Final-image {}: waiting to submit guides for {} s (active {}, paused "
                     "until frame {} at frame {}, context {}, swapchain {})",
                     providerName, (now - idleSince) / 1000, fg->IsActive(), fg->TargetFrame(), fg->FrameCount(),
                     fg->FrameGenerationContext() != nullptr, state.currentFGSwapchain != nullptr);
        }
    }
    else
        idleSince = 0;

    if (!usable || !fg->IsActive() || fg->IsPaused())
        return;

    // XeFG generates: OptiScaler spaces its presents and the pacing hooks forward, until a quarter second after the
    // last such frame. Streamline paces DLSSG's presents itself.
    if (!dlssg)
        SpaceFrameGeneration();

    // Optical flow has no camera: an identity view, a nominal projection and pixel motion at output size.
    fg->SetCameraValues(0.1f, 1000.0f, 1.5707963f, float(guides.width) / float(guides.height));
    fg->SetMVScale(1.0f, 1.0f);
    fg->SetJitter(0.0f, 0.0f);
    std::optional<xefg::FrameKey> cutKey;
    bool providerResetRequested = false;
    if(cutOwner){
        if(!sourceAttempt || !AmdPresentExperimental::LegacyGuideSafety::Valid(guides.submittedFrame) ||
           guides.submittedFrame.source!=cutSource)return;
        cutKey=cutOwner->BindSourceFrame(fg->FrameCount(),fg->LatencyFrameId(fg->FrameCount()));
        if(!cutKey || cutKey->epoch!=cutWitness.epoch)return;
        auto quality=xefg::GuideQuality::Ready;
        if(guides.lowConfidence && !guides.f5LocalConfidence)
            quality=guides.f5CleanRecovery ? xefg::GuideQuality::CleanRecovery : xefg::GuideQuality::Unreliable;
        const xefg::SourceFrame current{cutWitness.owner,cutSource,guides.submittedFrame.epoch,
            sourceAttempt,guides.submittedFrame.serial,0,quality};
        providerResetRequested = cutOwner->PrepareFinalImageReset(*cutKey,current,guides.cut);
        fg->SetReset(providerResetRequested,cutKey->ringIndex);
    }else {
        const bool historyReset = fg->FinalImageHistory().Prepare(fg->FrameCount(), fg->GetIndex());
        providerResetRequested = guides.ResetForNativeFg() || historyReset;
        fg->SetReset(providerResetRequested);
    }
    fg->SetInterpolationRect(guides.width, guides.height);

    Dx12Resource resource {};
    resource.width = guides.width;
    resource.height = guides.height;
    resource.state = D3D12_RESOURCE_STATE_COMMON;
    resource.validity = FG_ResourceValidity::UntilPresent;
    resource.type = FG_ResourceType::Velocity;
    resource.resource = guides.motion.Get();
    const bool motionTagged = cutKey ? cutOwner->SetResourceForFrame(*cutKey,&resource) : fg->SetResource(&resource);
    resource.type = FG_ResourceType::Depth;
    resource.resource = guides.depth.Get();
    const bool depthTagged = cutKey ? cutOwner->SetResourceForFrame(*cutKey,&resource) : fg->SetResource(&resource);
    admissionGuard.handed=motionTagged && depthTagged;

    static IFGFeature* reportedProvider = nullptr;
    static std::string_view reportedName;
    static DlssNr::LegacyFrame::SourceStamp reportedSource{};
    // G3: the 600th rejection in a row by an XeFG that never dispatched deactivates it once here.
    const auto retiredLine = Lemmylevni::FinalImageRetire::Offer(Lemmylevni::FinalImageRetire::Route::Dx12, fg,
        dynamic_cast<XeFG_Dx12*>(fg), motionTagged && depthTagged);
    if (retiredLine)
    {
        LOG_WARN("{}", *retiredLine);
    }
    if (!motionTagged || !depthTagged)
    {
        auto* xefgProvider = dynamic_cast<XeFG_Dx12*>(fg);
        // G2: first rejection at once, then at most one reasoned summary every 10 s.
        if (auto line = Lemmylevni::FgTagReject::Describe(Lemmylevni::FgTagReject::Route::Dx12, fg, xefgProvider,
                providerName, motionTagged, depthTagged))
        {
            LOG_WARN("Final-image NR: {}", *line);
        }
        if (!retiredLine && (!xefgProvider || !xefgProvider->RecoverableAdmission()))
            fg->Deactivate();
    }
    else if (reportedProvider != fg || reportedName != providerName || reportedSource != cutSource)
    {
        reportedProvider = fg;
        reportedName = providerName;
        reportedSource = cutSource;
        LOG_INFO("Final-image NR: {} takes optical-flow motion and depth at {}x{} on the game's queue", providerName,
                 guides.width, guides.height);
    }

    // Every 5 s while guides reach the provider: queued guide/reset inputs and
    // wrapper Present calls. These counters prove neither SDK consumption of a
    // reset nor scanout. Scope the interval to one provider and source.
    static ULONGLONG since = 0;
    static UINT frames = 0, changed = 0, guideResetRequests = 0, providerResetRequests = 0;
    static UINT64 presentsBefore = 0;
    static IFGFeature* metricsProvider = nullptr;
    static std::string_view metricsName;
    static DlssNr::LegacyFrame::SourceStamp metricsSource{};
    const auto now = GetTickCount64();
    if (since == 0 || now - since > 6000 || metricsProvider != fg || metricsName != providerName || metricsSource != cutSource)
    {
        since = now;
        metricsProvider = fg;
        metricsName = providerName;
        metricsSource = cutSource;
        frames = changed = guideResetRequests = providerResetRequests = 0;
        presentsBefore = _fgOutputPresents;
        _fgLongestGapMs = 0;
        return;
    }
    frames++;
    changed += neural && AmdPresentExperimental::LastFrameModified();
    guideResetRequests += guides.reset;
    providerResetRequests += providerResetRequested;
    if (now - since < 5000)
        return;
    const double seconds = (now - since) / 1000.0;
    const double perFrame = double(_fgOutputPresents - presentsBefore) / frames;
    LOG_INFO(
        "Final-image {}: guideInputs/s={:.1f} wrapperPresents/s={:.1f} (calls/input={:.2f}, longestWrapperGapMs={:.1f}), "
        "NRmodifiedInputs={}/{} guideResetRequests={} providerResetRequests={} (SDK consumption/display not measured)",
        providerName, frames / seconds, perFrame * frames / seconds, perFrame, _fgLongestGapMs.load(), changed, frames,
        guideResetRequests, providerResetRequests);
    since = now;
    frames = changed = guideResetRequests = providerResetRequests = 0;
    presentsBefore = _fgOutputPresents;
    _fgLongestGapMs = 0;
}

void MenuOverlayDx::ApplyThemeStyle() { MenuOverlayBase::ApplyThemeStyle(); }
