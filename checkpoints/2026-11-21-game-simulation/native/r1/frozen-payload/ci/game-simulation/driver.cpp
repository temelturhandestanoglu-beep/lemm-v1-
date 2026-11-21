#include "backend.h"
#include "DanielRuntime.h"
#include <d3d12sdklayers.h>
#include <dxgidebug.h>
#include <chrono>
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
static long long Micros() { return std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-started).count(); }
static void Event(const char* name, std::string fields = {}, long long timestamp = -1)
{
    trace << "{\"event\":\"" << name << "\",\"t\":" << (timestamp >= 0 ? timestamp : Micros()/1000) << fields << "}\n";
    if (!trace) throw std::runtime_error("event log write failed");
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
    CallerGetDevice caller{};
    Device()
    {
        ComPtr<ID3D12Debug> debug;
        auto debugHr = D3D12GetDebugInterface(IID_PPV_ARGS(&debug));
        if (SUCCEEDED(debugHr)) debug->EnableDebugLayer();
        auto debugDxgi = DXGIGetDebugInterface1(0, IID_PPV_ARGS(&dxgi));
        Hr(CreateDXGIFactory2(dxgi ? DXGI_CREATE_FACTORY_DEBUG : 0, IID_PPV_ARGS(&factory)), "CreateDXGIFactory2");
        ComPtr<IDXGIAdapter1> adapter;
        Hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
        DXGI_ADAPTER_DESC1 desc{};
        Hr(adapter->GetDesc1(&desc), "adapter desc");
        Require((desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0, "WARP software adapter required");
        Hr(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice");
        auto infoHr = device.As(&info);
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
    void CheckDebug()
    {
        UINT64 dCount = info ? info->GetNumStoredMessagesAllowedByRetrievalFilter() : 0;
        UINT64 xCount = dxgi ? dxgi->GetNumStoredMessagesAllowedByRetrievalFilters(DXGI_DEBUG_ALL) : 0;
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
        for (UINT64 i = 0; i < xCount; ++i) {
            SIZE_T bytes = 0;
            Hr(dxgi->GetMessage(DXGI_DEBUG_ALL, i, nullptr, &bytes), "DXGI message size");
            std::vector<BYTE> storage(bytes);
            auto* msg = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(storage.data());
            Hr(dxgi->GetMessage(DXGI_DEBUG_ALL, i, msg, &bytes), "DXGI message");
            if (msg->Severity <= DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR) {
                ++errors; std::cerr << msg->pDescription << '\n';
            }
        }
        Event("debug", std::format(",\"d3dMessages\":{},\"dxgiMessages\":{},\"errors\":{}", dCount, xCount, errors));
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
        Hr(dev.device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &desc,
              D3D12_RESOURCE_STATE_RENDER_TARGET, nullptr, IID_PPV_ARGS(&source)), "create source");
        dev.device->CreateRenderTargetView(source.Get(), nullptr, srcRtv);
        ctx.source = source.Get(); freshSource = true;
        UINT64 bytes = 0;
        dev.device->GetCopyableFootprints(&desc, 0, 1, 0, &footprint, nullptr, nullptr, &bytes);
        D3D12_RESOURCE_DESC rb{};
        rb.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; rb.Width = bytes;
        rb.Height = rb.DepthOrArraySize = rb.MipLevels = rb.SampleDesc.Count = 1;
        rb.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR; hp.Type = D3D12_HEAP_TYPE_READBACK;
        Hr(dev.device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rb,
               D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&readback)), "create readback");
    }
    void Begin()
    {
        Hr(allocator->Reset(), "allocator reset");
        Hr(list->Reset(allocator.Get(), nullptr), "list reset");
    }
    void Barrier(ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
    {
        auto barrier = Transition(r, a, b);
        list->ResourceBarrier(1, &barrier);
    }
    void Submit()
    {
        Hr(list->Close(), "list close");
        ID3D12CommandList* batch[] = {list.Get()};
        queue->ExecuteCommandLists(1, batch);
        Hr(queue->Signal(fence.Get(), ++signal), "queue signal");
        Hr(fence->SetEventOnCompletion(signal, fenceEvent), "fence event");
        Require(WaitForSingleObject(fenceEvent, 10000) == WAIT_OBJECT_0, "10s fence timeout");
        auto completed = fence->GetCompletedValue();
        Require(completed != UINT64_MAX && completed >= signal, "fence or device removed");
    }
    void Window(bool minimize)
    {
        ShowWindow(window, minimize ? SW_MINIMIZE : SW_RESTORE);
        Pump();
        Require(bool(IsIconic(window)) == minimize, "window minimize/restore");
        Log("window", std::format(",\"iconic\":{}", !!IsIconic(window)));
    }
    HRESULT Present(UINT flags, bool one, const char* purpose)
    {
        Pump();
        const auto prior = endpoint.calls, local = endpoint.localCalls, gen = ctx.gate.Generation();
        DXGI_PRESENT_PARAMETERS p{};
        auto callStart = Micros();
        auto hr = one ? wrapper->Present1Impl(0, flags, &p) : wrapper->PresentImpl(0, flags);
        auto wrapperUs = Micros()-callStart;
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
        // Every submitted list has completed. Backbuffer references are scoped to Image.
        source.Reset(); readback.Reset(); ctx.source = nullptr;
        auto hr = chain->ResizeBuffers(2, newW, newH, DXGI_FORMAT_R8G8B8A8_UNORM, 0);
        Hr(hr, "ResizeBuffers");
        w = newW; h = newH;
        ctx.gate.Resized();
        Require(SetWindowPos(window, nullptr, 0, 0, w, h, SWP_NOMOVE|SWP_NOZORDER|SWP_NOACTIVATE),
                "resize client");
        Pump();
        Resources();
        DXGI_SWAP_CHAIN_DESC1 desc{};
        Hr(chain->GetDesc1(&desc), "resized desc");
        Require(desc.Width == w && desc.Height == h && !ctx.gate.Ready(), "resize dimensions/gate");
        Log("resize", std::format(",\"w\":{},\"h\":{},\"hr\":{},\"ready\":{}", desc.Width, desc.Height,
                                  unsigned(hr), ctx.gate.Ready()));
        Probes();
    }
    Result Evaluate(ID3D12Resource* target, unsigned count, unsigned slot)
    {
        params.Set("DLSSG.Backbuffer", source.Get()); params.Set("DLSSG.OutputInterpolated", target);
        params.Set("DLSSG.MultiFrameCount", count); params.Set("DLSSG.MultiFrameIndex", slot);
        params.Set("Width", w); params.Set("Height", h);
        params.Set("GameSim.Frame", frame); params.Set("GameSim.Generation", ctx.gate.Generation());
        const unsigned before = backendCalls;
        auto result = provider.D3D12_EvaluateFeature(list.Get(), feature, &params, nullptr);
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
        UINT index = chain->GetCurrentBackBufferIndex();
        ComPtr<ID3D12Resource> target;
        Hr(chain->GetBuffer(index, IID_PPV_ARGS(&target)), "image GetBuffer");
        dev.device->CreateRenderTargetView(target.Get(), nullptr, dstRtv);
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
        list->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(target.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_PRESENT);
        Submit();
        BYTE* data = nullptr;
        D3D12_RANGE all{0, static_cast<SIZE_T>(readback->GetDesc().Width)};
        Hr(readback->Map(0, &all, reinterpret_cast<void**>(&data)), "Map readback");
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
        if (capture) Capture(data, slot, mult, index);
        D3D12_RANGE empty{};
        readback->Unmap(0, &empty);
        Require(index == chain->GetCurrentBackBufferIndex(), "readback buffer changed before present");
        Require(Present(0, slot >= 0, "image") == S_OK, "frame Present did not return S_OK");
    }
    long long Group(unsigned mult, bool capture = false)
    {
        const auto begin = Micros();
        ++frame;
        Image(-1, mult, capture);
        for (unsigned i = 0; i < mult-1; ++i) Image(i, mult, capture && i == 0);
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
        Require(provider.D3D12_ReleaseFeature(feature) == Success, "release feature");
        feature = nullptr;
        Require(provider.D3D12_Shutdown1(dev.device.Get()) == Success, "shutdown provider");
        wrapper.reset(); endpoint.real = nullptr; ctx.chain = nullptr;
        chain.Reset();
        Require(DestroyWindow(window), "DestroyWindow");
        window = nullptr;
        CloseHandle(fenceEvent); fenceEvent = nullptr;
        Log("retire");
    }
};

static void Run(const std::string& name, unsigned seconds)
{
    Device device;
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
        directory = out.parent_path(); trace.open(out, std::ios::binary);
        Event("start", std::format(",\"case\":\"{}\",\"pid\":{},\"displayObserved\":false", name, GetCurrentProcessId()));
        Run(name, seconds);
        Event("end"); trace.close();
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << ex.what() << '\n';
        if (trace.is_open()) { Event("failed"); trace.flush(); }
        return 1;
    }
}
