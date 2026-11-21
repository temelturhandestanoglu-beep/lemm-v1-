#include "backend.h"
#include "DanielRuntime.h"
#include <d3d12sdklayers.h>
#include <dxgidebug.h>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
static const auto started = Clock::now();
static std::ofstream trace;
static fs::path directory;
static bool smokeTrace = false, transitionTrace = false;
static std::atomic<unsigned> callbackErrors{0};
static long long Micros() { return std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-started).count(); }
static void Event(const char* name, std::string fields = {}, long long timestamp = -1)
{
    trace << "{\"event\":\"" << name << "\",\"t\":" << (timestamp >= 0 ? timestamp : Micros()/1000) << fields << "}\n";
    if (smokeTrace) trace.flush();
    if (!trace) throw std::runtime_error("event log write failed");
}
// Keep the success trace schema stable. Cross-process stderr is flushed at both
// sides of each observed operation, including before native code can terminate.
template<class Call> static auto Stage(const char* name, Call call)
{
    if (!transitionTrace) return call();
    const DWORD savedError = GetLastError();
    std::fprintf(stderr, "%lld us ENTER %s\n", Micros(), name);
    std::fflush(stderr);
    SetLastError(savedError);
    if constexpr (std::is_void_v<decltype(call())>) {
        call();
        const DWORD error = GetLastError();
        std::fprintf(stderr, "%lld us RETURN %s\n", Micros(), name);
        std::fflush(stderr);
        SetLastError(error);
    } else {
        auto result = call();
        const DWORD error = GetLastError();
        std::fprintf(stderr, "%lld us RETURN %s value=0x%llx\n", Micros(), name,
                     static_cast<unsigned long long>(static_cast<std::make_unsigned_t<decltype(result)>>(result)));
        std::fflush(stderr);
        SetLastError(error);
        return result;
    }
}
static void CALLBACK LiveD3DMessage(D3D12_MESSAGE_CATEGORY category, D3D12_MESSAGE_SEVERITY severity,
                                    D3D12_MESSAGE_ID id, LPCSTR description, void*)
{
    if (severity > D3D12_MESSAGE_SEVERITY_ERROR) return;
    ++callbackErrors;
    // No graphics API calls are allowed from this runtime callback.
    std::fprintf(stderr, "%lld us D3D12 LIVE category=%u severity=%u id=%u %s\n",
                 Micros(), unsigned(category), unsigned(severity), unsigned(id), description);
    std::fflush(stderr);
}
static void Pump() {
    MSG message{};
    while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
}
class SoakTimer {
    HANDLE timer = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,
                                         TIMER_MODIFY_STATE | SYNCHRONIZE);
public:
    SoakTimer() { Require(timer != nullptr, "create high-resolution soak timer"); }
    ~SoakTimer() { CloseHandle(timer); }
    void WaitUntil(Clock::time_point deadline)
    {
        const auto us = std::chrono::duration_cast<std::chrono::microseconds>(deadline-Clock::now()).count();
        if (us <= 0) return;
        LARGE_INTEGER due{};
        due.QuadPart = -10*us; // relative due time in 100ns units
        Require(SetWaitableTimerEx(timer, &due, 0, nullptr, nullptr, nullptr, 0), "set soak timer");
        Require(WaitForSingleObject(timer, 1000) == WAIT_OBJECT_0, "soak pacing timeout");
    }
};
static const wchar_t* windowClass = L"OwnedWarpGameSimulation";
struct Device {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12InfoQueue> info;
    ComPtr<IDXGIInfoQueue> dxgi;
    ComPtr<ID3D12InfoQueue1> callbacks;
    DWORD cookie{};
    bool registered = false;
    UINT64 dxgiRead = 0;
    unsigned dxgiErrors = 0;
    unsigned dxgiNonSeriousStored = 0;
    bool dxgiFilterApplied = false;
    CallerGetDevice caller{};
    Device()
    {
        ComPtr<ID3D12Debug> debug;
        auto debugHr = D3D12GetDebugInterface(IID_PPV_ARGS(&debug));
        if (SUCCEEDED(debugHr)) debug->EnableDebugLayer();
        auto debugDxgi = DXGIGetDebugInterface1(0, IID_PPV_ARGS(&dxgi));
        Require(SUCCEEDED(debugDxgi) && dxgi, "DXGI diagnostic queue is required");
        // Install a storage filter BEFORE the factory/device can produce a large
        // volume of messages. Retrieval filtering or clearing after the fact
        // would conceal lost ERROR/CORRUPTION records.
        DXGI_INFO_QUEUE_MESSAGE_SEVERITY serious[] = {
            DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION,
            DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR
        };
        DXGI_INFO_QUEUE_FILTER seriousFilter{};
        seriousFilter.AllowList.NumSeverities = 2;
        seriousFilter.AllowList.pSeverityList = serious;
        Hr(dxgi->AddStorageFilterEntries(DXGI_DEBUG_ALL, &seriousFilter),
           "DXGI serious-only STORAGE filter");
        SIZE_T filterBytes = 0;
        Hr(dxgi->GetStorageFilter(DXGI_DEBUG_ALL, nullptr, &filterBytes),
           "DXGI storage filter length");
        Require(filterBytes >= sizeof(DXGI_INFO_QUEUE_FILTER), "DXGI storage filter unavailable");
        std::vector<BYTE> checkedFilterBytes(filterBytes);
        auto* checkedFilter = reinterpret_cast<DXGI_INFO_QUEUE_FILTER*>(checkedFilterBytes.data());
        Hr(dxgi->GetStorageFilter(DXGI_DEBUG_ALL, checkedFilter, &filterBytes),
           "DXGI storage filter readback");
        bool foundError = false, foundCorruption = false;
        for (UINT i = 0; i < checkedFilter->AllowList.NumSeverities; ++i) {
            const auto severity = checkedFilter->AllowList.pSeverityList[i];
            foundError |= severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR;
            foundCorruption |= severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION;
        }
        dxgiFilterApplied = foundError && foundCorruption;
        Require(dxgiFilterApplied, "DXGI serious-only storage filter was not installed");
        Hr(CreateDXGIFactory2(dxgi ? DXGI_CREATE_FACTORY_DEBUG : 0, IID_PPV_ARGS(&factory)), "CreateDXGIFactory2");
        ComPtr<IDXGIAdapter1> adapter;
        Hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
        DXGI_ADAPTER_DESC1 desc{};
        Hr(adapter->GetDesc1(&desc), "adapter desc");
        Require((desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0, "WARP software adapter required");
        Hr(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice");
        auto infoHr = device.As(&info);
        auto callbackHr = device.As(&callbacks);
        if (SUCCEEDED(callbackHr)) {
            callbackHr = callbacks->RegisterMessageCallback(LiveD3DMessage, D3D12_MESSAGE_CALLBACK_FLAG_NONE,
                                                            nullptr, &cookie);
            registered = SUCCEEDED(callbackHr);
        }
        std::fprintf(stderr, "D3D12 callback registration hr=0x%08x\n", unsigned(callbackHr));
        std::fflush(stderr);
        Event("device", std::format(",\"warp\":true,\"vendor\":{},\"debug\":{},\"info\":{},\"dxgiDebug\":{}",
              desc.VendorId, unsigned(debugHr), unsigned(infoHr), unsigned(debugDxgi)));
        auto fixture = fs::absolute(L"game-caller.dll");
        auto module = LoadLibraryExW(fixture.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
        Require(module != nullptr, "load owned caller");
        auto base = reinterpret_cast<const BYTE*>(module);
        auto dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
        Require(dos->e_magic == IMAGE_DOS_SIGNATURE, "caller DOS signature");
        auto nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
        Require(nt->Signature == IMAGE_NT_SIGNATURE, "caller PE signature");
        caller = reinterpret_cast<CallerGetDevice>(GetProcAddress(module, "FixtureGetDevice"));
        DanielRuntime::PublishFixtureModule(module, nt->OptionalHeader.SizeOfImage);
        Require(caller && DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(caller)) &&
                !DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(&Pump)), "owned caller classification");
        WNDCLASSW wc{};
        wc.lpfnWndProc = DefWindowProcW;
        wc.hInstance = GetModuleHandleW(nullptr);
        wc.lpszClassName = windowClass;
        Require(RegisterClassW(&wc) != 0, "RegisterClassW");
    }
    ~Device()
    {
        if (registered) callbacks->UnregisterMessageCallback(cookie);
    }
    UINT64 ReadDxgi()
    {
        const UINT64 count = dxgi ? dxgi->GetNumStoredMessagesAllowedByRetrievalFilters(DXGI_DEBUG_ALL) : 0;
        for (; dxgiRead < count; ++dxgiRead) {
            SIZE_T bytes = 0;
            Hr(dxgi->GetMessage(DXGI_DEBUG_ALL, dxgiRead, nullptr, &bytes), "DXGI message size");
            std::vector<BYTE> storage(bytes);
            auto* msg = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(storage.data());
            Hr(dxgi->GetMessage(DXGI_DEBUG_ALL, dxgiRead, msg, &bytes), "DXGI message");
            if (msg->Severity <= DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR) ++dxgiErrors;
            else ++dxgiNonSeriousStored;
            if (msg->Severity <= DXGI_INFO_QUEUE_MESSAGE_SEVERITY_WARNING) {
                std::fprintf(stderr, "%lld us DXGI severity=%u id=%u %s\n", Micros(), unsigned(msg->Severity),
                             unsigned(msg->ID), msg->pDescription);
                std::fflush(stderr);
            }
        }
        return count;
    }
    void Snapshot(const char* boundary)
    {
        const auto removed = device->GetDeviceRemovedReason();
        const auto messages = ReadDxgi();
        std::fprintf(stderr, "%lld us %s deviceRemovedReason=0x%08x DXGI messages=%llu errors=%u discarded=%llu denied=%llu\n",
                     Micros(), boundary, unsigned(removed), messages, dxgiErrors,
                     dxgi->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_ALL),
                     dxgi->GetNumMessagesDeniedByStorageFilter(DXGI_DEBUG_ALL));
        std::fflush(stderr);
    }
    void CheckDebug()
    {
        UINT64 dCount = info ? info->GetNumStoredMessagesAllowedByRetrievalFilter() : 0;
        UINT64 xCount = ReadDxgi();
        unsigned errors = 0;
        for (UINT64 i = 0; i < dCount; ++i) {
            SIZE_T bytes = 0;
            Hr(info->GetMessage(i, nullptr, &bytes), "D3D message size");
            std::vector<BYTE> storage(bytes);
            auto* msg = reinterpret_cast<D3D12_MESSAGE*>(storage.data());
            Hr(info->GetMessage(i, msg, &bytes), "D3D message");
            if (msg->Severity <= D3D12_MESSAGE_SEVERITY_ERROR) {
                ++errors; std::cerr << msg->pDescription << '\n';
            }
        }
        // All chain-owned graphics resources have been destroyed. Stop further
        // deliveries before taking the final count, including unstored errors.
        if (registered) {
            Hr(callbacks->UnregisterMessageCallback(cookie), "unregister D3D12 debug callback");
            registered = false;
        }
        const UINT64 stored = dxgi->GetNumStoredMessages(DXGI_DEBUG_ALL);
        const UINT64 allowed = dxgi->GetNumMessagesAllowedByStorageFilter(DXGI_DEBUG_ALL);
        const UINT64 denied = dxgi->GetNumMessagesDeniedByStorageFilter(DXGI_DEBUG_ALL);
        const UINT64 discarded = dxgi->GetNumMessagesDiscardedByMessageCountLimit(DXGI_DEBUG_ALL);
        errors = (std::max)(errors, callbackErrors.load()) + dxgiErrors;
        Event("debug", std::format(
            ",\"d3dMessages\":{},\"dxgiMessages\":{},\"errors\":{},\"dxgiFilterApplied\":{},\"dxgiStored\":{},\"dxgiAllowed\":{},\"dxgiDenied\":{},\"dxgiDiscarded\":{},\"dxgiErrors\":{},\"dxgiNonSeriousStored\":{}",
            dCount, xCount, errors, dxgiFilterApplied, stored, allowed, denied,
            discarded, dxgiErrors, dxgiNonSeriousStored));
        Require(dxgiFilterApplied, "DXGI storage filter unavailable");
        Require(discarded == 0, "DXGI diagnostic messages discarded by storage count limit");
        Require(stored == xCount, "DXGI retrieval does not cover stored diagnostic messages");
        Require(allowed >= stored, "DXGI accepted-message counter inconsistent");
        Require(dxgiNonSeriousStored == 0, "DXGI non-serious message passed serious-only storage filter");
        Require(!errors, "graphics debug ERROR/CORRUPTION");
    }
};

struct Chain {
    Device& dev;
    char id;
    unsigned w = 320, h = 180, frame = 0;
    HWND window{};
    HANDLE fenceEvent{};
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<IDXGISwapChain3> chain;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> source, readback;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};
    D3D12_CPU_DESCRIPTOR_HANDLE srcRtv{}, dstRtv{};
    UINT64 signal = 0;
    ObservedEndpoint endpoint;
    std::unique_ptr<WrappedIDXGISwapChain4> wrapper;
    Context ctx;
    Nvngx_Daniel provider;
    Parameters params;
    NVSDK_NGX_Handle* feature{};
    bool freshSource = true;
    std::string Prefix() const { return std::format(",\"chain\":\"{}\",\"gen\":{}", id, ctx.gate.Generation()); }
    void Log(const char* name, std::string fields = {}) const { Event(name, Prefix() + fields); }
    Chain(Device& d, char name) : dev(d), id(name)
    {
        window = CreateWindowExW(0, windowClass, L"Owned D3D12 WARP game", WS_POPUP, name == 'A' ? 20 : 380,
                                 20, w, h, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
        Require(window != nullptr, "CreateWindowExW");
        ShowWindow(window, SW_SHOWNOACTIVATE);
        UpdateWindow(window);
        Pump();
        RECT client{};
        Require(GetClientRect(window, &client) && client.right >= 320 && client.bottom >= 180 &&
                IsWindowVisible(window), "shown client window");
        D3D12_COMMAND_QUEUE_DESC q{};
        q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Hr(d.device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)), "CreateCommandQueue");
        DXGI_SWAP_CHAIN_DESC1 desc{};
        desc.Width = w; desc.Height = h; desc.BufferCount = 2;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.SampleDesc.Count = 1;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        ComPtr<IDXGISwapChain1> created;
        auto factoryHr = CreateNative(d.factory.Get(), queue.Get(), window, desc, &created);
        Hr(factoryHr, "native factory/bind block");
        Hr(created.As(&chain), "QI swapchain3");
        endpoint.real = chain.Get();
        wrapper.reset(new WrappedIDXGISwapChain4{endpoint, endpoint, queue.Get(), window});
        ctx.chain = chain.Get(); ctx.queue = queue.Get(); ctx.getDevice = d.caller; ctx.label = name;
        Hr(d.device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)), "CreateCommandAllocator");
        Hr(d.device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)), "CreateCommandList");
        Hr(list->Close(), "initial Close");
        ctx.list = list.Get();
        Hr(d.device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "CreateFence");
        fenceEvent = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        Require(fenceEvent != nullptr, "CreateEventW fence");
        D3D12_DESCRIPTOR_HEAP_DESC hd{};
        hd.NumDescriptors = 2; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
        Hr(d.device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "CreateDescriptorHeap");
        srcRtv = heap->GetCPUDescriptorHandleForHeapStart();
        dstRtv = srcRtv;
        dstRtv.ptr += d.device->GetDescriptorHandleIncrementSize(hd.Type);
        ctx.targetRtv = dstRtv;
        Resources();
        ComPtr<ID3D12CommandQueue> resolved;
        auto qhr = d.caller(chain.Get(), &__uuidof(ID3D12CommandQueue), reinterpret_cast<void**>(resolved.GetAddressOf()));
        Hr(qhr, "factory queue lookup");
        Require(Identity(resolved.Get()) == Identity(queue.Get()), "native creation queue identity");
        Log("open", std::format(",\"w\":{},\"h\":{},\"visible\":{},\"queue\":{},\"resolved\":{},\"factoryHr\":{},\"queueHr\":{},\"list\":{}",
            client.right, client.bottom, !!IsWindowVisible(window), Identity(queue.Get()), Identity(resolved.Get()),
            unsigned(factoryHr), unsigned(qhr), Identity(list.Get())));
        Require(provider.D3D12_Init(725, L"owned-simulation", d.device.Get(), nullptr, NVSDK_NGX_Version_API) == Success,
                "provider Init");
        params.Set("GameSim.Context", static_cast<void*>(&ctx));
        Require(provider.D3D12_PopulateParameters_Impl(&params) == Success && provider.getMaxFakeFramesCount() == 5,
                "provider MFG capacity");
        size_t scratch = SIZE_MAX;
        Require(provider.D3D12_GetScratchBufferSize(NVSDK_NGX_Feature_FrameGeneration, &params, &scratch) == Success &&
                scratch == 0, "scratch query");
        Begin();
        Require(provider.D3D12_CreateFeature(list.Get(), NVSDK_NGX_Feature_FrameGeneration, &params, &feature) == Success &&
                feature, "provider feature");
        Submit();
        Log("feature", std::format(",\"handle\":{},\"capacity\":5", reinterpret_cast<uintptr_t>(feature)));
    }
    void Resources()
    {
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = w; desc.Height = h; desc.DepthOrArraySize = 1; desc.MipLevels = 1;
        desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM; desc.SampleDesc.Count = 1;
        desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
        D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        hp.CreationNodeMask = hp.VisibleNodeMask = 1;
        Hr(Stage("CreateCommittedResource(source)", [&] {
            return dev.device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &desc,
                   D3D12_RESOURCE_STATE_RENDER_TARGET, nullptr, IID_PPV_ARGS(&source));
        }), "create source");
        Stage("CreateRenderTargetView(source)", [&] { dev.device->CreateRenderTargetView(source.Get(), nullptr, srcRtv); });
        ctx.source = source.Get(); freshSource = true;
        UINT64 bytes = 0;
        Stage("GetCopyableFootprints", [&] {
            dev.device->GetCopyableFootprints(&desc, 0, 1, 0, &footprint, nullptr, nullptr, &bytes);
        });
        D3D12_RESOURCE_DESC rb{};
        rb.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rb.Width = bytes;
        rb.Height = rb.DepthOrArraySize = rb.MipLevels = rb.SampleDesc.Count = 1;
        rb.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR; hp.Type = D3D12_HEAP_TYPE_READBACK;
        Hr(Stage("CreateCommittedResource(readback)", [&] {
            return dev.device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rb,
                   D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&readback));
        }), "create readback");
    }
    void Begin()
    {
        Hr(Stage("command allocator Reset", [&] { return allocator->Reset(); }), "allocator reset");
        Hr(Stage("command list Reset", [&] { return list->Reset(allocator.Get(), nullptr); }), "list reset");
    }
    void Barrier(ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
    {
        auto barrier = Transition(r, a, b);
        list->ResourceBarrier(1, &barrier);
    }
    void Submit()
    {
        Hr(Stage("command list Close", [&] { return list->Close(); }), "list close");
        ID3D12CommandList* batch[] = {list.Get()};
        Stage("ExecuteCommandLists", [&] { queue->ExecuteCommandLists(1, batch); });
        DrainQueue();
    }
    void DrainQueue()
    {
        Hr(Stage("ID3D12CommandQueue::Signal", [&] { return queue->Signal(fence.Get(), ++signal); }), "queue signal");
        Hr(Stage("ID3D12Fence::SetEventOnCompletion", [&] { return fence->SetEventOnCompletion(signal, fenceEvent); }),
           "fence event");
        auto wait = Stage("WaitForSingleObject(fence)", [&] { return WaitForSingleObject(fenceEvent, 10000); });
        Require(wait == WAIT_OBJECT_0, "10s fence timeout");
        auto completed = Stage("ID3D12Fence::GetCompletedValue", [&] { return fence->GetCompletedValue(); });
        Require(completed != UINT64_MAX && completed >= signal, "fence or device removed");
    }
    void Window(bool minimize)
    {
        Stage(minimize ? "ShowWindow(minimize)" : "ShowWindow(restore)", [&] {
            return ShowWindow(window, minimize ? SW_MINIMIZE : SW_RESTORE);
        });
        Stage("dispatch minimize/restore messages", [&] { Pump(); });
        Require(bool(IsIconic(window)) == minimize, "window minimize/restore");
        Log("window", std::format(",\"iconic\":{}", !!IsIconic(window)));
    }
    HRESULT Present(UINT flags, bool one, const char* purpose)
    {
        Pump();
        const auto prior = endpoint.calls, local = endpoint.localCalls, gen = ctx.gate.Generation();
        DXGI_PRESENT_PARAMETERS p{};
        long long wrapperUs = 0;
        auto hr = Stage(one ? "Present1Impl" : "PresentImpl", [&] {
            const auto callStart = Micros();
            const auto result = one ? wrapper->Present1Impl(0, flags, &p) : wrapper->PresentImpl(0, flags);
            wrapperUs = Micros()-callStart;
            return result;
        });
        auto delta = endpoint.calls-prior;
        if (delta) Require(delta == 1 && endpoint.lastFlags == flags && endpoint.lastPresent1 == one &&
                           hr == endpoint.lastResult, "wrapper/native observation mismatch");
        ctx.gate.Observe(gen, endpoint, prior);
        Log("present", std::format(",\"purpose\":\"{}\",\"flags\":{},\"hr\":{},\"delta\":{},\"local\":{},\"one\":{},\"buffer\":{},\"postBuffer\":{},\"ready\":{},\"wrapperUs\":{},\"nativeUs\":{}",
               purpose, flags, unsigned(hr), delta, endpoint.localCalls-local, one,
               delta ? int(endpoint.lastBuffer) : -1, delta ? int(endpoint.postBuffer) : -1, ctx.gate.Ready(),
               wrapperUs, delta ? endpoint.lastNativeUs : 0));
        return hr;
    }
    void Probes()
    {
        auto test = Present(DXGI_PRESENT_TEST, false, "probe");
        Require(SUCCEEDED(test) && !ctx.gate.Ready(), "cold TEST readiness");
        std::promise<void> held, release;
        auto signalHeld = held.get_future();
        auto releaseLock = release.get_future();
        std::jthread other([&] {
            OwnedLockGuard lock(wrapper->_localMutex, 17);
            held.set_value();
            releaseLock.wait();
        });
        signalHeld.wait();
        HRESULT hr;
        try { hr = Present(DXGI_PRESENT_DO_NOT_WAIT, true, "busy"); }
        catch (...) { release.set_value(); throw; }
        release.set_value();
        other.join();
        Require(hr == DXGI_ERROR_WAS_STILL_DRAWING && !ctx.gate.Ready(), "busy DO_NOT_WAIT");
    }
    void Resize(unsigned newW, unsigned newH)
    {
        transitionTrace = smokeTrace;
        std::fprintf(stderr, "%lld us RESIZE chain=%c gen=%u frame=%u from=%ux%u to=%ux%u lastFence=%llu\n",
                     Micros(), id, ctx.gate.Generation(), frame, w, h, newW, newH, signal);
        std::fflush(stderr);
        Stage("snapshot before drain", [&] { dev.Snapshot("before resize drain"); });
        // Image's readback fence precedes Present. This new signal is ordered
        // after Present on the same DIRECT creation queue.
        Stage("drain after last Present", [&] { DrainQueue(); });
        std::fprintf(stderr, "resize drain completed chain=%c signal=%llu\n", id, signal);
        Stage("release source", [&] { return source.Reset(); });
        Stage("release readback", [&] { return readback.Reset(); });
        ctx.source = nullptr;
        Stage("snapshot before ResizeBuffers", [&] { dev.Snapshot("before ResizeBuffers"); });
        auto hr = Stage("IDXGISwapChain::ResizeBuffers", [&] {
            return chain->ResizeBuffers(2, newW, newH, DXGI_FORMAT_R8G8B8A8_UNORM, 0);
        });
        Stage("snapshot after ResizeBuffers", [&] { dev.Snapshot("after ResizeBuffers"); });
        Hr(hr, "ResizeBuffers");
        w = newW; h = newH;
        ctx.gate.Resized();
        auto moved = Stage("SetWindowPos", [&] {
            return SetWindowPos(window, nullptr, 0, 0, w, h, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
        });
        if (!moved) Hr(HRESULT_FROM_WIN32(GetLastError()), "resize client SetWindowPos");
        Require(moved, "resize client");
        Stage("dispatch resize window messages", [&] { Pump(); });
        Stage("rebuild size-dependent resources", [&] { Resources(); });
        DXGI_SWAP_CHAIN_DESC1 desc{};
        Hr(Stage("IDXGISwapChain1::GetDesc1", [&] { return chain->GetDesc1(&desc); }), "resized desc");
        Require(desc.Width == w && desc.Height == h && !ctx.gate.Ready(), "resize dimensions/gate");
        Log("resize", std::format(",\"w\":{},\"h\":{},\"hr\":{},\"ready\":{}", desc.Width, desc.Height,
                                  unsigned(hr), ctx.gate.Ready()));
        Stage("new-generation TEST and busy probes", [&] { Probes(); });
        Stage("snapshot after resize probes", [&] { dev.Snapshot("after resize probes"); });
    }
    Result Evaluate(ID3D12Resource* target, unsigned count, unsigned slot)
    {
        params.Set("DLSSG.Backbuffer", source.Get()); params.Set("DLSSG.OutputInterpolated", target);
        params.Set("DLSSG.MultiFrameCount", count); params.Set("DLSSG.MultiFrameIndex", slot);
        params.Set("Width", w); params.Set("Height", h);
        params.Set("GameSim.Frame", frame); params.Set("GameSim.Generation", ctx.gate.Generation());
        const unsigned before = backendCalls;
        auto result = Stage("D3D12_EvaluateFeature", [&] {
            return provider.D3D12_EvaluateFeature(list.Get(), feature, &params, nullptr);
        });
        auto observed = before != backendCalls ? lastPacket : Receipt{};
        Log("attempt", std::format(",\"frame\":{},\"slot\":{},\"count\":{},\"result\":{},\"before\":{},\"after\":{},\"pf\":{},\"pi\":{},\"pc\":{},\"pg\":{},\"w\":{},\"h\":{},\"source\":{},\"target\":{},\"queue\":{},\"list\":{},\"handle\":{}",
              frame, slot, count, unsigned(result), before, backendCalls, observed.frame, observed.slot, observed.count,
              observed.generation, observed.width, observed.height, observed.source, observed.target,
              observed.queue, observed.list, observed.handle));
        return result;
    }
    void Capture(const BYTE* data, int slot, unsigned mult, UINT index)
    {
        auto filename = std::format("capture-{}-g{}-f{}-s{}.ppm", id, ctx.gate.Generation(), frame, slot);
        std::ofstream ppm(directory/filename, std::ios::binary);
        ppm << "P3\n" << w << ' ' << h << "\n255\n";
        for (unsigned y = 0; y < h; ++y) {
            auto row = data + y * footprint.Footprint.RowPitch;
            for (unsigned x = 0; x < w; ++x)
                ppm << unsigned(row[4*x]) << ' ' << unsigned(row[4*x+1]) << ' ' << unsigned(row[4*x+2]) << ' ';
            ppm << '\n';
        }
        ppm.close();
        Require(bool(ppm), "PPM write");
        Log("capture", std::format(",\"file\":\"{}\",\"frame\":{},\"slot\":{},\"mult\":{},\"buffer\":{},\"fence\":{}",
                                  filename, frame, slot, mult, index, signal));
    }
    void Image(int slot, unsigned mult, bool capture)
    {
        Begin();
        UINT index = Stage("GetCurrentBackBufferIndex(image)", [&] { return chain->GetCurrentBackBufferIndex(); });
        ComPtr<ID3D12Resource> target;
        Hr(Stage("GetBuffer(image)", [&] { return chain->GetBuffer(index, IID_PPV_ARGS(&target)); }), "image GetBuffer");
        Stage("CreateRenderTargetView(image)", [&] { dev.device->CreateRenderTargetView(target.Get(), nullptr, dstRtv); });
        Barrier(target.Get(), D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_RENDER_TARGET);
        Clear(list.Get(), dstRtv, 231, 7, 199); // distinct untouched output
        if (slot < 0) {
            if (!freshSource) Barrier(source.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_RENDER_TARGET);
            RenderSource(list.Get(), srcRtv, frame, ctx.gate.Generation(), id, w, h);
            Barrier(source.Get(), D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_SOURCE);
            freshSource = false;
            Barrier(target.Get(), D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_DEST);
            list->CopyResource(target.Get(), source.Get());
            Barrier(target.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COPY_SOURCE);
        } else {
            Require(Evaluate(target.Get(), mult-1, slot) == Success, "Evaluate during healthy group failed");
            Barrier(target.Get(), D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_SOURCE);
        }
        D3D12_TEXTURE_COPY_LOCATION from{}, to{};
        from.pResource = target.Get(); from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        to.pResource = readback.Get(); to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; to.PlacedFootprint = footprint;
        Stage("CopyTextureRegion(readback)", [&] { list->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr); });
        Barrier(target.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_PRESENT);
        Submit();
        BYTE* data = nullptr;
        D3D12_RANGE all{0, static_cast<SIZE_T>(readback->GetDesc().Width)};
        Hr(Stage("Map(readback)", [&] { return readback->Map(0, &all, reinterpret_cast<void**>(&data)); }),
           "Map readback");
        data += footprint.Offset;
        auto pixel = [&](LONG x, LONG y) {
            uint32_t value;
            memcpy(&value, data + y*footprint.Footprint.RowPitch + 4*x, 4);
            return value;
        };
        LONG x,y,sx,sy; ScenePosition(frame, slot, w, h, x,y); ScenePosition(frame, -1, w,h,sx,sy);
        Log("image", std::format(",\"frame\":{},\"slot\":{},\"mult\":{},\"w\":{},\"h\":{},\"x\":{},\"y\":{},\"anchor\":{},\"moving\":{},\"outside\":{},\"sourceShape\":{},\"buffer\":{},\"source\":{},\"target\":{},\"fence\":{},\"completed\":{}",
              frame, slot, mult, w,h,x,y,pixel(2,2),pixel(x,y),pixel(x+15,y),pixel(sx,sy),
              index, Identity(source.Get()), Identity(target.Get()), signal, fence->GetCompletedValue()));
        if (capture) Stage("capture mapped pixels", [&] { Capture(data, slot, mult, index); });
        D3D12_RANGE empty{};
        readback->Unmap(0, &empty);
        Require(index == chain->GetCurrentBackBufferIndex(), "readback buffer changed before present");
        Require(Present(0, slot >= 0, "image") == S_OK, "frame Present did not return S_OK");
    }
    long long Group(unsigned mult, bool capture = false)
    {
        const auto begin = Micros();
        ++frame;
        Stage("source Image", [&] { Image(-1, mult, capture); });
        for (unsigned i = 0; i < mult-1; ++i)
            Stage("generated Image", [&] { Image(i, mult, capture && i == 0); });
        const auto end = Micros();
        Event("group", Prefix() + std::format(",\"frame\":{},\"mult\":{},\"beginUs\":{},\"endUs\":{},\"workUs\":{}",
              frame, mult, begin, end, end-begin), end/1000);
        trace.flush();
        return end/1000;
    }
    void Fault(Result expected)
    {
        Begin();
        ComPtr<ID3D12Resource> target;
        Hr(chain->GetBuffer(chain->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&target)), "fault GetBuffer");
        Require(Evaluate(target.Get(), 1, 0) == expected, "sticky failure result mismatch");
        Submit(); // no GPU write on rejected calls
    }
    void Retire()
    {
        transitionTrace = true; // Outside the timed groups, including on soak.
        std::fprintf(stderr, "%lld us RETIRE chain=%c gen=%u frame=%u queue=%p lastFence=%llu\n",
                     Micros(), id, ctx.gate.Generation(), frame, static_cast<void*>(queue.Get()), signal);
        std::fflush(stderr);
        // The last Image fence certifies readback before Present. Wait for the
        // same queue again before releasing anything referenced by that Present.
        Stage("retirement post-Present drain", [&] { DrainQueue(); });
        std::fprintf(stderr, "%lld us RETIRE drain completed chain=%c signal=%llu\n", Micros(), id, signal);
        std::fflush(stderr);
        Require(Stage("retirement ReleaseFeature", [&] { return provider.D3D12_ReleaseFeature(feature); }) == Success,
                "release feature");
        feature = nullptr;
        Require(Stage("retirement Shutdown1", [&] { return provider.D3D12_Shutdown1(dev.device.Get()); }) == Success,
                "shutdown provider");
        Stage("retirement release wrapper", [&] { wrapper.reset(); });
        endpoint.real = nullptr; ctx.chain = nullptr;
        Stage("retirement release native swapchain", [&] { return chain.Reset(); });
        Require(Stage("retirement DestroyWindow", [&] { return DestroyWindow(window); }), "DestroyWindow");
        window = nullptr;
        Require(Stage("retirement CloseHandle(fence event)", [&] { return CloseHandle(fenceEvent); }),
                "close fence event");
        fenceEvent = nullptr;
        Log("retire");
    }
};

static void RunCase(Device& device, const std::string& name, unsigned seconds)
{
    Chain a(device, 'A');
    if (name == "game") {
        a.Probes();
        a.Group(2, true); a.Group(3, true);
        a.Resize(640, 360); a.Group(4, true); a.Group(5, true);
        a.Window(true);
        Hr(a.Present(0, true, "minimized"), "minimized Present1");
        a.Window(false);
        a.Resize(320, 180); a.Group(6, true);
        Chain b(device, 'B');
        b.Probes(); b.Group(3);
        a.Group(2);
        a.Retire();
        b.Group(4);
        b.Retire();
    } else if (name == "early" || name == "injected") {
        Chain b(device, 'B');
        a.Probes();
        if (name == "injected") a.Group(2);
        b.Group(2);
        const Result expected = name == "early" ? NVSDK_NGX_Result_FAIL_NotInitialized : NVSDK_NGX_Result_FAIL_PlatformError;
        a.ctx.inject = name == "injected";
        a.Fault(expected);
        a.ctx.inject = false;
        a.Fault(expected); b.Fault(expected);
        a.Retire(); b.Retire();
    } else if (name == "soak") {
        Require(seconds == 300, "soak requires 300s");
        SoakTimer timer;
        auto nextStart = Clock::now();
        auto first = a.Group(2);
        auto last = first;
        while (last - first < seconds * 1000LL + 2) {
            Pump();
            timer.WaitUntil(nextStart + std::chrono::milliseconds(50));
            nextStart = Clock::now();
            last = a.Group(2 + a.frame % 5);
        }
        a.Retire();
    } else throw std::runtime_error("unknown case");
}
static void Run(const std::string& name, unsigned seconds)
{
    Device device;
    RunCase(device, name, seconds);
    device.CheckDebug();
}
int main(int argc, char** argv)
{
    try {
        std::string name;
        fs::path out;
        unsigned seconds = 0;
        for (int i = 1; i+1 < argc; i += 2) {
            std::string key = argv[i];
            if (key == "--case") name = argv[i+1];
            else if (key == "--out") out = argv[i+1];
            else if (key == "--seconds") seconds = unsigned(std::stoul(argv[i+1]));
            else throw std::runtime_error("unknown argument");
        }
        Require(!name.empty() && !out.empty() && !fs::exists(out), "new --out and --case required");
        smokeTrace = name != "soak";
        directory = out.parent_path(); trace.open(out, std::ios::binary);
        Event("start", std::format(",\"case\":\"{}\",\"pid\":{},\"displayObserved\":false", name, GetCurrentProcessId()));
        Run(name, seconds);
        Require(callbackErrors.load() == 0, "late graphics debug ERROR/CORRUPTION");
        Event("end"); trace.close();
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << ex.what() << '\n';
        if (trace.is_open()) { Event("failed"); trace.flush(); }
        return 1;
    }
}
