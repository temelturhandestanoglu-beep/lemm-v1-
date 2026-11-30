#pragma once

#include "ChildFgSettings.h"
#include "PresentExperimental.h"

#include <Config.h>
#include <Logger.h>
#include <State.h>
#include <proxies/XeFG_Proxy.h>
#include <proxies/XeFGPacing.h>
#include <proxies/XeLL_Proxy.h>
#include <low_latency/input/input_xell.h>
#include <telemetry/LemmylevniMeasure.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <thread>

// XeFG for a game that does not present through DXGI, used by the OpenGL route: a D3D12 swapchain in
// a child window covering the game's client area, fed with the final-image NR colour and its
// optical-flow guides.
namespace AmdPresentExperimental
{
inline LRESULT CALLBACK FgWindowProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam)
{
    if (message == WM_NCHITTEST)
        return HTTRANSPARENT;
    if (message == WM_MOUSEACTIVATE)
        return MA_ACTIVATE;
    return DefWindowProcW(window, message, wparam, lparam);
}

struct FgPresenter
{
    // Names the route in every log line, "Vulkan" or "OpenGL".
    const char* api = "";

    static void Log(const char* message, xefg_swapchain_logging_level_t level, void* api)
    {
        if (level >= XEFG_SWAPCHAIN_LOGGING_LEVEL_WARNING)
            LOG_WARN("{} XeFG SDK: {}", static_cast<const char*>(api), message);
    }

    HWND window = nullptr;
    xefg_swapchain_handle_t context = nullptr;
    xell_context_handle_t xell = nullptr;
    ComPtr<IDXGISwapChain3> swap;
    ComPtr<ID3D12Fence> fence;
    // The application queue and both sides of the copy must survive an ambiguous
    // submission. The SDK may also keep UNTIL_NEXT_PRESENT tags on a partial frame.
    ComPtr<ID3D12CommandQueue> workQueue;
    struct CopySlot
    {
        ComPtr<ID3D12CommandAllocator> allocator;
        ComPtr<ID3D12GraphicsCommandList> command;
        ComPtr<ID3D12Resource> hudless, back, overlay, colour;
        uint64_t value = 0, registered = 0;
        HANDLE completed = nullptr;
    };
    std::array<CopySlot, 2> copies;
    unsigned nextCopy = 0;
    bool copyBusy = false;
    HANDLE inputWait = nullptr; // auto-reset; closed only where copy events are closed
    std::uint64_t inputWaits = 0, inputLate = 0;
    double inputWaitSumMs = 0, inputWaitMaxMs = 0;
    ComPtr<ID3D12Resource> taggedMotion, taggedDepth;
    bool retiring = false, offRejected = false, destroyRejected = false;
    uint64_t retirementMarker = 0;
    uint64_t serial = 0;
    uint32_t frameId = 0;
    ChildFgSettings settings;
    ChildFgDiagnostics diagnostics;
    int maximum = 0;
    bool enabled = false;
    bool visible = false;
    bool resetOnResume = true;
    std::chrono::steady_clock::time_point previous {};
    // Why generated frames are not shown, logged when it changes.
    const char* waiting = nullptr;

    void Show(bool show)
    {
        if (!window)
            return;
        const int command = show ? SW_SHOWNA : SW_HIDE;
        if (GetWindowThreadProcessId(window, nullptr) == GetCurrentThreadId())
            ShowWindow(window, command);
        else
            ShowWindowAsync(window, command);
        visible = childFgShown = show;
        childFgStatusOwner.store(show ? reinterpret_cast<std::uintptr_t>(this) : 0);
    }

    void Pause()
    {
        if (context && enabled && !offRejected)
        {
            if (XeFGProxy::SetEnabled()(context, false) == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                enabled = false;
            else
            {
                offRejected = retiring = true;
                diagnostics.Fail(this, context, api, Lemmylevni::Telemetry::Issue::SdkRejected);
            }
        }
        if (visible)
            Show(false);
        resetOnResume = true;
        previous = {};
        diagnostics.Paused(context, api);
    }

    bool CanWrite(DWORD waitMs = 0)
    {
        if (retiring || taggedMotion)
            return Release();
        if (!fence)
            return true;
        uint64_t completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
            return Release();
        if (waitMs)
        {
            uint64_t newest = 0;
            for (const auto& copy : copies)
                if (copy.value > completed) newest = (std::max)(newest, copy.value);
            if (newest)
            {
                if (!inputWait) inputWait = CreateEventW(nullptr, FALSE, FALSE, nullptr);
                const auto waitStart = std::chrono::steady_clock::now();
                if (inputWait && ResetEvent(inputWait) &&
                    SUCCEEDED(fence->SetEventOnCompletion(newest, inputWait)))
                    WaitForSingleObject(inputWait, waitMs);
                completed = fence->GetCompletedValue();
                if (completed == UINT64_MAX)
                    return Release();
                const double waited = std::chrono::duration<double, std::milli>(
                    std::chrono::steady_clock::now() - waitStart).count();
                ++inputWaits;
                inputWaitSumMs += waited;
                inputWaitMaxMs = (std::max)(inputWaitMaxMs, waited);
                const bool late = completed < newest;
                Lemmylevni::Measure::Count(late ? Lemmylevni::Measure::Counter::GlInputLate
                                                : Lemmylevni::Measure::Counter::GlInputWait);
                if (late && ++inputLate == 1)
                    LOG_WARN("{} XeFG: the previous copy was still running after {} ms; this frame stays native", api, waitMs);
                if (inputWaits % 300 == 0)
                    LOG_INFO("{} XeFG input wait: {} waits, {} late, mean/max {:.3f}/{:.3f} ms", api, inputWaits,
                             inputLate, inputWaitSumMs / inputWaits, inputWaitMaxMs);
            }
        }
        bool pending = false;
        for (auto& copy : copies)
        {
            if (copy.value > completed)
                pending = true;
            else
            {
                copy.back.Reset();
                copy.overlay.Reset();
                copy.colour.Reset();
            }
        }
        // GL owns one shared colour/overlay pair. A free output slot cannot
        // authorize the CPU/GL producer to overwrite an input still being read.
        if (pending)
        {
            Pause();
            return false;
        }
        return true;
    }

    bool Release()
    {
        if (destroyRejected)
            return false;
        retiring = true;
        Pause();
        if (context && workQueue && fence && fence->GetCompletedValue() != UINT64_MAX)
        {
            // This marker follows Execute, Present and the last Off on THIS queue.
            // An unsuccessful Signal has no serial that can be observed as proof.
            if (!retirementMarker)
            {
                if (FAILED(workQueue->Signal(fence.Get(), ++serial)))
                    return false;
                retirementMarker = serial;
            }
            if (fence->GetCompletedValue() < retirementMarker)
                return false;
        }

        for (auto& copy : copies)
        {
            copy.back.Reset();
            copy.overlay.Reset();
            copy.colour.Reset();
        }
        swap.Reset(); // release all application proxy/backbuffer refs before XeFG Destroy
        const auto oldContext = context;
        if (context && XeFGProxy::Destroy()(context) != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            // The application fence says nothing about private SDK queues.
            // Never reuse or call Destroy again on an ambiguous handle.
            destroyRejected = true;
            return diagnostics.Fail(this, context, api, Lemmylevni::Telemetry::Issue::SdkRejected);
        }
        context = nullptr;
        taggedMotion.Reset();
        taggedDepth.Reset();
        if (xell && XeLLProxy::DestroyContext()(xell) != XELL_RESULT_SUCCESS)
        {
            destroyRejected = true;
            return diagnostics.Fail(this, nullptr, api, Lemmylevni::Telemetry::Issue::XeLlInitialization);
        }
        diagnostics.Released(this, oldContext, api);
        xell = nullptr;
        for (auto& copy : copies)
        {
            // The covering marker (or device removal) above also covers every
            // event registration, including one whose 100 ms wait timed out.
            if (copy.completed)
                CloseHandle(copy.completed);
            copy = {};
        }
        if (inputWait)
        {
            // The same retirement marker covers this registration (newest <= serial).
            CloseHandle(inputWait);
            inputWait = nullptr;
        }
        nextCopy = 0;
        copyBusy = false;
        fence.Reset();
        workQueue.Reset();
        if (window && !DestroyWindow(window))
            PostMessageW(window, WM_CLOSE, 0, 0);
        window = nullptr;
        frameId = 0;
        serial = retirementMarker = 0;
        retiring = offRejected = false;
        maximum = 0;
        settings.Reset();
        enabled = false;
        visible = childFgShown = false;
        childFgStatusOwner.store(0);
        resetOnResume = true;
        previous = {};
        return true;
    }

    static constexpr wchar_t kClassName[] = L"OptiScalerXeFG";

    // Disabled, so the parent gets the mouse over it, and without WM_PARENTNOTIFY, which would be
    // sent to the parent's thread and wait for it.
    static HWND NewChild(HWND parent, uint32_t width, uint32_t height)
    {
        return CreateWindowExW(WS_EX_TRANSPARENT | WS_EX_NOPARENTNOTIFY, kClassName, L"",
                               WS_CHILD | WS_VISIBLE | WS_DISABLED, 0, 0, width, height, parent, nullptr,
                               GetModuleHandleW(nullptr), nullptr);
    }

    // A child window belongs to the thread that creates it, and the parent's thread sends it
    // messages and waits for the answer, as when the game destroys its window. Many games present
    // from a thread that never reads messages, so off the parent's thread the child gets a thread of
    // its own that does, until the window is gone.
    static HWND CreateChild(HWND parent, uint32_t width, uint32_t height)
    {
        if (GetWindowThreadProcessId(parent, nullptr) == GetCurrentThreadId())
            return NewChild(parent, width, height);

        struct Shared
        {
            std::mutex mutex;
            std::condition_variable created;
            HWND window = nullptr;
            bool done = false, abandoned = false;
        };
        auto shared = std::make_shared<Shared>();
        std::thread(
            [shared, parent, width, height]
            {
                const HWND child = NewChild(parent, width, height);
                {
                    std::lock_guard lock(shared->mutex);
                    if (shared->abandoned)
                    {
                        if (child)
                            DestroyWindow(child);
                        return;
                    }
                    shared->window = child;
                    shared->done = true;
                }
                shared->created.notify_one();
                while (child && IsWindow(child))
                {
                    MsgWaitForMultipleObjects(0, nullptr, FALSE, 100, QS_ALLINPUT);
                    MSG message;
                    while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE))
                    {
                        TranslateMessage(&message);
                        DispatchMessageW(&message);
                    }
                }
            })
            .detach();

        std::unique_lock lock(shared->mutex);
        if (!shared->created.wait_for(lock, std::chrono::seconds(2), [&] { return shared->done; }))
            shared->abandoned = true;
        return shared->window;
    }

    bool Create(HWND parent, ID3D12Device* device, ID3D12CommandQueue* queue, uint32_t width, uint32_t height,
                DXGI_FORMAT format)
    {
        using Lemmylevni::Telemetry::Issue;
        if (retiring || window || context)
            return false;
        diagnostics.Begin(this, api);
        if (!parent || !XeFGProxy::InitXeFG() || !XeFGProxy::D3D12CreateContext() || !XeFGProxy::GetProperties() ||
            !XeFGProxy::D3D12InitFromSwapChainDesc() || !XeFGProxy::D3D12GetSwapChainPtr() ||
            !XeFGProxy::D3D12TagFrameResource() || !XeFGProxy::TagFrameConstants() || !XeFGProxy::SetPresentId() ||
            !XeFGProxy::SetEnabled() || !XeFGProxy::GetLastPresentStatus() || !XeFGProxy::Destroy())
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        static bool registered = []
        {
            // A live or quarantined child can still enter its window procedure
            // or SDK logging callback. Their code must survive until process exit.
            HMODULE module = nullptr;
            if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                                    reinterpret_cast<LPCWSTR>(&FgWindowProc), &module))
                return false;
            WNDCLASSW type {};
            type.lpfnWndProc = FgWindowProc;
            type.hInstance = GetModuleHandleW(nullptr);
            type.lpszClassName = kClassName;
            return RegisterClassW(&type) != 0;
        }();
        if (!registered)
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        window = CreateChild(parent, width, height);
        if (!window)
        {
            LOG_ERROR("{} XeFG: child window failed ({})", api, GetLastError());
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        }
        // The child is created visible; the FPS overlay counts XeFG's frames from here.
        visible = childFgShown = true;
        childFgStatusOwner.store(reinterpret_cast<std::uintptr_t>(this));
        workQueue = queue;
        if (FAILED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))))
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        const auto created = XeFGProxy::D3D12CreateContext()(device, &context);
        if (created != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("{} XeFG: D3D12CreateContext failed ({})", api, (int) created);
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        }
        if (XeFGProxy::SetLoggingCallback())
            XeFGProxy::SetLoggingCallback()(context, XEFG_SWAPCHAIN_LOGGING_LEVEL_WARNING, Log, const_cast<char*>(api));
        if (!XeLLProxy::InitXeLL() || !XeLLProxy::RealD3D12CreateContext() || !XeLLProxy::RealDestroyContext() ||
            !XeLLProxy::RealSetSleepMode() || !XeLLProxy::SetSleepMode() ||
            !XeLLProxy::DestroyContext() || !XeFGProxy::SetLatencyReduction())
        {
            LOG_ERROR("{} XeFG: XeLL functions unavailable", api);
            return diagnostics.Fail(this, nullptr, api, Issue::XeLlInitialization);
        }
        InputXeLL::xell_input_handle_t local = nullptr;
        const auto xellCreated = InputXeLL::D3D12CreateLocalContext(device, &local);
        xell = reinterpret_cast<xell_context_handle_t>(local);
        if (xellCreated != XELL_RESULT_SUCCESS)
        {
            LOG_ERROR("{} XeFG: XeLL context failed ({})", api, (int) xellCreated);
            return diagnostics.Fail(this, nullptr, api, Issue::XeLlInitialization);
        }
        xell_sleep_params_t sleep {};
        sleep.bLowLatencyMode = true;
        const auto sleepSet = XeLLProxy::SetSleepMode()(xell, &sleep);
        const auto latencySet = XeFGProxy::SetLatencyReduction()(context, xell);
        if (sleepSet != XELL_RESULT_SUCCESS || latencySet != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        {
            LOG_ERROR("{} XeFG: XeLL setup failed ({}, {})", api, (int) sleepSet, (int) latencySet);
            return diagnostics.Fail(this, nullptr, api, Issue::XeLlInitialization);
        }
        xefg_swapchain_properties_t properties {};
        const auto queried = XeFGProxy::GetProperties()(context, &properties);
        if (queried != XEFG_SWAPCHAIN_RESULT_SUCCESS || properties.maxSupportedInterpolations == 0)
        {
            LOG_ERROR("{} XeFG: GetProperties failed ({}, maximum {})", api, (int) queried,
                      properties.maxSupportedInterpolations);
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        }
        maximum = static_cast<int>(properties.maxSupportedInterpolations);
        DXGI_SWAP_CHAIN_DESC1 description {};
        description.Width = width;
        description.Height = height;
        description.Format = format;
        description.SampleDesc.Count = 1;
        description.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        description.BufferCount = 3;
        description.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        description.Scaling = DXGI_SCALING_STRETCH;
        xefg_swapchain_d3d12_init_params_t parameters {};
        parameters.maxInterpolatedFrames = properties.maxSupportedInterpolations;
        parameters.uiMode = XEFG_SWAPCHAIN_UI_MODE_BACKBUFFER_HUDLESS;
        ComPtr<IDXGIFactory2> factory;
        const auto factoryResult = CreateDXGIFactory1(IID_PPV_ARGS(&factory));
        if (FAILED(factoryResult))
        {
            LOG_ERROR("{} XeFG: DXGI factory failed ({:X})", api, (UINT) factoryResult);
            return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        }
        {
            ScopedVulkanCreatingSC creating;
            const auto initialized = XeFGProxy::D3D12InitFromSwapChainDesc()(context, window, &description, nullptr,
                                                                             queue, factory.Get(), &parameters);
            if (initialized != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                LOG_ERROR("{} XeFG: InitFromSwapChainDesc failed ({})", api, (int) initialized);
                return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
            }
            const auto obtained = XeFGProxy::D3D12GetSwapChainPtr()(context, IID_PPV_ARGS(&swap));
            if (obtained != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                LOG_ERROR("{} XeFG: GetSwapChainPtr failed ({})", api, (int) obtained);
                return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
            }
        }
        // The back buffer carries OptiScaler's menu and overlays and the hudless copy only the game, so
        // XeFG interpolates the game and lays the overlay unwarped over every generated frame.
        if (XeFGProxy::SetUiCompositionState())
        {
            const auto composition =
                XeFGProxy::SetUiCompositionState()(context, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED);
            if (composition != XEFG_SWAPCHAIN_RESULT_SUCCESS)
                LOG_WARN("{} XeFG: UI composition unavailable ({})", api, (int) composition);
        }
        D3D12_HEAP_PROPERTIES heap { D3D12_HEAP_TYPE_DEFAULT };
        D3D12_RESOURCE_DESC hudlessDesc {};
        hudlessDesc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        hudlessDesc.Width = width;
        hudlessDesc.Height = height;
        hudlessDesc.DepthOrArraySize = hudlessDesc.MipLevels = 1;
        hudlessDesc.Format = format;
        hudlessDesc.SampleDesc.Count = 1;
        for (auto& copy : copies)
        {
            if (FAILED(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &hudlessDesc,
                                                       D3D12_RESOURCE_STATE_COMMON, nullptr,
                                                       IID_PPV_ARGS(&copy.hudless))) ||
                FAILED(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,
                                                     IID_PPV_ARGS(&copy.allocator))) ||
                FAILED(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, copy.allocator.Get(), nullptr,
                                                 IID_PPV_ARGS(&copy.command))) ||
                FAILED(copy.command->Close()))
                return diagnostics.Fail(this, nullptr, api, Issue::XeFgInitialization);
        }
        const DWORD parentThread = GetWindowThreadProcessId(parent, nullptr);
        LOG_INFO(
            "{} XeFG presenter created at {}x{}, maximum {} interpolations; parent thread {}, presenter thread {}, "
            "window thread {}",
            api, width, height, maximum, parentThread, GetCurrentThreadId(), GetWindowThreadProcessId(window, nullptr));
        diagnostics.Created(context, api);
        return true;
    }

    // `overlaid` is the final image with OptiScaler's overlay drawn on it, `colour` the same image without.
    bool Present(ID3D12Resource* overlaid, ID3D12Resource* colour, const AmdPresentExperimental::Guides& guides,
                 ID3D12CommandQueue* queue)
    {
        using Lemmylevni::Telemetry::Issue;
        using Lemmylevni::Telemetry::Motion;
        copyBusy = false;
        if (retiring || taggedMotion || !swap || queue != workQueue.Get())
            return diagnostics.Fail(this, context, api, Issue::XeFgInitialization);
        if (!guides.motion || !guides.depth || !guides.width || !guides.height)
            return diagnostics.Fail(this, context, api, Issue::MotionInvalid, Motion::Invalid);
        if (!settings.Apply(context, maximum, api))
            return diagnostics.Fail(this, context, api, Issue::SdkRejected);
        uint64_t completedCopy = fence->GetCompletedValue();
        if (completedCopy == UINT64_MAX)
            return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
        // Poll the previous frame, but wait only when this output slot is reused.
        for (auto& previousCopy : copies)
        {
            if (previousCopy.value <= completedCopy)
            {
                previousCopy.back.Reset();
                previousCopy.overlay.Reset();
                previousCopy.colour.Reset();
            }
        }
        auto& copy = copies[nextCopy];
        if (copy.value > completedCopy)
        {
            if (!copy.completed)
                copy.completed = CreateEventW(nullptr, TRUE, FALSE, nullptr);
            if (!copy.completed)
                return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
            if (copy.registered != copy.value)
            {
                if (!ResetEvent(copy.completed) || FAILED(fence->SetEventOnCompletion(copy.value, copy.completed)))
                    return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
                copy.registered = copy.value;
            }
            const DWORD waited = WaitForSingleObject(copy.completed, 100);
            if (waited != WAIT_OBJECT_0 && waited != WAIT_TIMEOUT)
                return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
            completedCopy = fence->GetCompletedValue();
            if (completedCopy == UINT64_MAX)
                return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
            if (completedCopy < copy.value)
            {
                // Keep the registered event and all inputs alive. This frame is
                // native; a later frame may reuse the slot after completion.
                copyBusy = true;
                return false;
            }
        }
        auto& allocator = copy.allocator;
        auto& command = copy.command;
        auto& hudless = copy.hudless;
        auto& telemetry = ChildFgSettings::Telemetry(api);
        const auto telemetryKey = reinterpret_cast<std::uintptr_t>(context);
        telemetry.SetDisplayTarget(telemetryKey, GetCurrentProcessId(), reinterpret_cast<std::uintptr_t>(window));
        telemetry.SetMotion(telemetryKey, Motion::Unknown, Util::MillisecondsNow());
        ComPtr<ID3D12Resource> back;
        if (FAILED(swap->GetBuffer(swap->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&back))) ||
            FAILED(allocator->Reset()) || FAILED(command->Reset(allocator.Get(), nullptr)))
            return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
        AmdPresentExperimental::Transition(command.Get(), back.Get(), D3D12_RESOURCE_STATE_PRESENT,
                                           D3D12_RESOURCE_STATE_COPY_DEST);
        command->CopyResource(back.Get(), overlaid);
        AmdPresentExperimental::Transition(command.Get(), back.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                                           D3D12_RESOURCE_STATE_PRESENT);
        AmdPresentExperimental::Transition(command.Get(), hudless.Get(), D3D12_RESOURCE_STATE_COMMON,
                                           D3D12_RESOURCE_STATE_COPY_DEST);
        command->CopyResource(hudless.Get(), colour);
        AmdPresentExperimental::Transition(command.Get(), hudless.Get(), D3D12_RESOURCE_STATE_COPY_DEST,
                                           D3D12_RESOURCE_STATE_COMMON);
        if (FAILED(command->Close()))
            return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
        ID3D12CommandList* lists[] { command.Get() };
        copy.back = back;
        copy.overlay = overlaid;
        copy.colour = colour;
        copy.value = ++serial;
        queue->ExecuteCommandLists(1, lists);
        if (FAILED(queue->Signal(fence.Get(), copy.value)))
        {
            retiring = true;
            return diagnostics.Fail(this, context, api, Issue::PresentationFailed);
        }
        // XeFG was initialized with workQueue and the identity check above
        // keeps these copies and the matching Present on that same queue.
        // UNTIL_NEXT_PRESENT permits subsequent queued writes after Present;
        // only allocator/list reuse and CPU/GL input writes require completion.
        const uint32_t id = ++frameId;
        taggedMotion = guides.motion;
        taggedDepth = guides.depth;
        auto tag = [&](xefg_swapchain_resource_type_t type, ID3D12Resource* resource)
        {
            xefg_swapchain_d3d12_resource_data_t data {};
            data.type = type;
            data.validity = XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT;
            data.resourceSize = { guides.width, guides.height };
            data.pResource = resource;
            data.incomingState = D3D12_RESOURCE_STATE_COMMON;
            return XeFGProxy::D3D12TagFrameResource()(context, nullptr, id, &data) == XEFG_SWAPCHAIN_RESULT_SUCCESS;
        };
        if (!tag(XEFG_SWAPCHAIN_RES_MOTION_VECTOR, guides.motion.Get()) ||
            !tag(XEFG_SWAPCHAIN_RES_DEPTH, guides.depth.Get()) || !tag(XEFG_SWAPCHAIN_RES_HUDLESS_COLOR, hudless.Get()))
            return diagnostics.Fail(this, context, api, Issue::SdkRejected);
        xefg_swapchain_frame_constant_data_t constants {};
        for (int i : { 0, 5, 10, 15 })
            constants.viewMatrix[i] = constants.projectionMatrix[i] = 1.0f;
        constants.motionVectorScaleX = constants.motionVectorScaleY = 1.0f;
        const auto now = std::chrono::steady_clock::now();
        const float elapsed = previous.time_since_epoch().count()
                                  ? std::chrono::duration<float, std::milli>(now - previous).count()
                                  : 16.7f;
        previous = now;
        // The present to present time holds XeFG's own spacing, so any period it was once pushed to (a hitch, a
        // load) holds itself up: the burst is spread over it and the next one measures it again. Asking for 90%
        // lets the period come back down to what the game needs; a game slower than that keeps it at its own pace.
        constants.frameRenderTime = std::clamp(elapsed * 0.9f, 1.0f, 100.0f);
        XeFGPacing::NoteFedFrameTime(constants.frameRenderTime);
        constants.resetHistory = resetOnResume || guides.ResetForNativeFg() || elapsed > 250.0f;
        if (XeFGProxy::TagFrameConstants()(context, id, &constants) != XEFG_SWAPCHAIN_RESULT_SUCCESS ||
            XeFGProxy::SetPresentId()(context, id) != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            return diagnostics.Fail(this, context, api, Issue::SdkRejected);
        Lemmylevni::FrameProvenance::Published.Handoff(guides.provenance,id,GetTickCount64());
        telemetry.SetMotion(telemetryKey, Motion::Estimated, Util::MillisecondsNow());
        if (!enabled)
        {
            if (XeFGProxy::SetEnabled()(context, true) != XEFG_SWAPCHAIN_RESULT_SUCCESS)
                return diagnostics.Fail(this, context, api, Issue::SdkRejected, Motion::Estimated);
            enabled = true;
        }
        if (!visible)
            Show(true);
        ScopedVulkanCreatingSC creating;
        if (swap->Present(0, 0) != S_OK)
        {
            Lemmylevni::FrameProvenance::Published.Present(guides.provenance,GetTickCount64(),false);
            telemetry.Present(telemetryKey, Util::MillisecondsNow(), false, false, 0, enabled, false, 0);
            return diagnostics.Fail(this, context, api, Issue::PresentationFailed, Motion::Estimated);
        }
        Lemmylevni::FrameProvenance::Published.Present(guides.provenance,GetTickCount64(),true);
        taggedMotion.Reset();
        taggedDepth.Reset();
        nextCopy = (nextCopy + 1) % copies.size();
        resetOnResume = false;
        if (telemetry.Enabled() || id == 2 || id % 30 == 0)
        {
            xefg_swapchain_present_status_t status {};
            const auto result = XeFGProxy::GetLastPresentStatus()(context, &status);
            telemetry.Present(telemetryKey, Util::MillisecondsNow(), true,
                result == XEFG_SWAPCHAIN_RESULT_SUCCESS, status.framesPresented,
                status.isFrameGenEnabled != 0, status.frameGenResult == XEFG_SWAPCHAIN_RESULT_SUCCESS,
                static_cast<int>(result == XEFG_SWAPCHAIN_RESULT_SUCCESS ? status.frameGenResult : result),reinterpret_cast<std::uintptr_t>(this));
            if (result == XEFG_SWAPCHAIN_RESULT_SUCCESS && (id == 2 || id % 30 == 0))
                LOG_INFO("{} XeFG: kare {}, sunuma gönderilen {}, kare üretimi açık {}, sonuç {}, görünür {}", api, id,
                         status.framesPresented, status.isFrameGenEnabled, (int) status.frameGenResult,
                         IsWindowVisible(window) != FALSE);
        }
        return true;
    }

    // Shows generated frames in a D3D12 child window over the game's own window. `overlaid` carries the menu
    // and overlays drawn over the NR output in `colour`, so they stay visible over the generated frames. Paused
    // while the game is in the background. After a failure NR can resume once child retirement is confirmed.
    void Step(HWND hwnd, ID3D12Device* device, ID3D12CommandQueue* queue, ID3D12Resource* overlaid,
              ID3D12Resource* colour, const AmdPresentExperimental::Guides& guides, bool& failed)
    {
        if (!CanWrite())
            return;
        // Destroying the game's window destroys the child with it, and a new game window gets a child of its own.
        if (window && (!IsWindow(window) || GetParent(window) != hwnd))
        {
            LOG_INFO("{} XeFG: the game window changed, the presenter is created again", api);
            if (!Release())
                return;
        }

        const bool wantFg = Config::Instance()->FGEnabled.value_or_default() &&
                            State::Instance().activeFgInput == FGInput::Upscaler &&
                            State::Instance().activeFgOutput == FGOutput::XeFG;
        const HWND root = GetAncestor(hwnd, GA_ROOT);
        const HWND foreground = GetForegroundWindow();
        const bool background = root && IsWindowVisible(root) && foreground && GetAncestor(foreground, GA_ROOT) != root;
        const char* reason = !wantFg                           ? nullptr
                             : background                      ? "the game window is in the background"
                             : failed                          ? "it failed earlier"
                             : !guides.motion || !guides.depth ? "the optical-flow guides are not ready"
                                                               : nullptr;
        if (reason != waiting)
        {
            if (reason != nullptr)
                LOG_INFO("{} XeFG waiting: {}", api, reason);
            waiting = reason;
        }
        if (!wantFg || background)
        {
            if (window && (enabled || visible))
            {
                Pause();
                LOG_INFO("{} XeFG paused while {}", api,
                         !wantFg ? "frame generation is off" : "game window is in background");
            }
            if (!wantFg)
                failed = false;
        }
        if (wantFg && !background && !failed && guides.motion && guides.depth)
        {
            const auto description = colour->GetDesc();
            if (!window && !Create(hwnd, device, queue, static_cast<uint32_t>(description.Width), description.Height,
                                   description.Format))
            {
                Release();
                failed = true;
                LOG_ERROR("{} XeFG: D3D12 presenter initialization failed", api);
            }
            if (!failed && window && !Present(overlaid, colour, guides, queue))
            {
                if (copyBusy)
                    Pause();
                else
                {
                    Release();
                    failed = true;
                    LOG_ERROR("{} XeFG: presentation failed; NR can resume after child retirement", api);
                }
            }
        }
        else if (window && !guides.motion)
            Pause();
        if (wantFg && !background && !failed && (!guides.motion || !guides.depth))
            diagnostics.WaitingForGuides(this, context, api);
    }
};
} // namespace AmdPresentExperimental
