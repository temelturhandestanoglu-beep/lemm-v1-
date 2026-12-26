// Start, play and exit with the packaged OptiScaler.dll as dxgi.dll beside this program, on WARP (no graphics card): what the
// source tests cannot see. No NR, no upscaler and no frame generation runs here: those need the card.
//   acilis217.exe <times> <dx12|dx11|threads|leave|leave11> ...   runs itself once for every start and reads its exit code
//     dx12, dx11  a window, a swapchain, 120 frames, the menu opened and closed, two resizes, a second swapchain, everything released
//     threads     the same on D3D12 while three other threads list the adapters and make devices of their own, as loading threads do
//     leave       ends in the middle of play with the device, the swapchain and the frames in flight alive, as games do (leave11: D3D11)
// The settings file beside the program is the package's own. Exit code 0 only when every start ended with 0 and OptiScaler.log names
// no hook that could not be installed. "threads:8" makes eight starts of that one.
// Settings from outside: ACILIS_MS so many milliseconds a frame, ACILIS_TIMES the 120 frames so many times over (the 32-bit
// bridge's second process needs about a second to come up), ACILIS_LIMIT so many seconds for one start, ACILIS_DEBUG=1 the D3D12
// debug layer (d3d12SDKLayers.dll beside the D3D12Core.dll in use); then every error it reports fails the start.
#define NOMINMAX
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <d3d11_1.h>
#include <d3d12.h>
#include <dxgi1_6.h>

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <string>
#include <thread>
#include <utility>
#include <vector>

template <typename T> struct Com
{
    T* p = nullptr;
    Com() = default;
    Com(const Com&) = delete;
    Com& operator=(const Com&) = delete;
    ~Com() { Reset(); }
    void Reset()
    {
        if (p)
            p->Release();
        p = nullptr;
    }
    T* operator->() const { return p; }
    T** Out()
    {
        Reset();
        return &p;
    }
    void** Void() { return reinterpret_cast<void**>(Out()); }
};

static std::wstring Folder()
{
    wchar_t path[MAX_PATH] {};
    GetModuleFileNameW(nullptr, path, MAX_PATH);
    std::wstring s = path;
    return s.substr(0, s.find_last_of(L'\\'));
}

[[noreturn]] static void Fail(const char* what, HRESULT hr = S_OK)
{
    std::printf("  FAIL %s, hr 0x%08X\n", what, unsigned(hr));
    std::fflush(stdout);
    TerminateProcess(GetCurrentProcess(), 3);
    std::abort();
}
static void Check(HRESULT hr, const char* what)
{
    if (FAILED(hr))
        Fail(what, hr);
}

static LONG WINAPI Crash(EXCEPTION_POINTERS* e)
{
    HMODULE module = nullptr;
    wchar_t name[MAX_PATH] = L"?";
    const auto at = reinterpret_cast<LPCWSTR>(e->ExceptionRecord->ExceptionAddress);
    if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT, at, &module))
        GetModuleFileNameW(module, name, MAX_PATH);
    std::printf("  CRASH 0x%08X in %ls+0x%llX, thread %lu\n", unsigned(e->ExceptionRecord->ExceptionCode), name,
                static_cast<unsigned long long>(reinterpret_cast<const char*>(at) - reinterpret_cast<const char*>(module)),
                GetCurrentThreadId());
    std::fflush(stdout);
    TerminateProcess(GetCurrentProcess(), e->ExceptionRecord->ExceptionCode);
    return EXCEPTION_EXECUTE_HANDLER;
}

using MakeFactory = HRESULT(WINAPI*)(UINT, REFIID, void**);
static MakeFactory makeFactory = nullptr;
static PFN_D3D12_CREATE_DEVICE makeDevice12 = nullptr;
static PFN_D3D11_CREATE_DEVICE makeDevice11 = nullptr;

static void Load()
{
    const auto dxgi = LoadLibraryW((Folder() + L"\\dxgi.dll").c_str());
    if (!dxgi)
        Fail("OptiScaler (dxgi.dll beside the program) does not load", HRESULT_FROM_WIN32(GetLastError()));
    makeFactory = reinterpret_cast<MakeFactory>(GetProcAddress(dxgi, "CreateDXGIFactory2"));
    makeDevice12 = reinterpret_cast<PFN_D3D12_CREATE_DEVICE>(GetProcAddress(LoadLibraryW(L"d3d12.dll"), "D3D12CreateDevice"));
    makeDevice11 = reinterpret_cast<PFN_D3D11_CREATE_DEVICE>(GetProcAddress(LoadLibraryW(L"d3d11.dll"), "D3D11CreateDevice"));
    if (!makeFactory || !makeDevice12 || !makeDevice11)
        Fail("an entry point is missing");
}

static unsigned returnedKeys = 0;
static LRESULT CALLBACK Proc(HWND w, UINT m, WPARAM a, LPARAM b)
{
    if (m == WM_KEYDOWN && a == VK_F18)
        ++returnedKeys;
    return DefWindowProcW(w, m, a, b);
}
static HWND Window(int width, int height)
{
    WNDCLASSW c {};
    c.lpfnWndProc = Proc;
    c.hInstance = GetModuleHandleW(nullptr);
    c.lpszClassName = L"acilis217";
    RegisterClassW(&c);
    RECT r { 0, 0, width, height };
    AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, FALSE);
    const auto w = CreateWindowExW(0, c.lpszClassName, L"acilis217", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 40, 40, r.right - r.left,
                                   r.bottom - r.top, nullptr, nullptr, c.hInstance, nullptr);
    if (!w)
        Fail("no window", HRESULT_FROM_WIN32(GetLastError()));
    return w;
}
static int Number(const char* name, int otherwise)
{
    const char* text = std::getenv(name);
    return text ? std::atoi(text) : otherwise;
}
static void Messages()
{
    MSG m;
    while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE))
    {
        TranslateMessage(&m);
        DispatchMessageW(&m);
    }
}
static void Key(HWND w, WPARAM key)
{
    const LPARAM scan = LPARAM(MapVirtualKeyW(UINT(key), MAPVK_VK_TO_VSC)) << 16 | 1;
    PostMessageW(w, WM_KEYDOWN, key, scan);
    PostMessageW(w, WM_KEYUP, key, scan | LPARAM(0xC0000000));
}

// Only used in the isolated 32-bit WARP fixture. The 64-bit helper polls keys in a separate process.
bool Foreground(HWND window)
{
    const HWND current = GetForegroundWindow();
    if (current == window)
        return true;
    // Bringing forward a window of a blocked thread would wait for it.
    if (GetWindowThreadProcessId(window, nullptr) != GetCurrentThreadId())
        return false;
    // With no foreground window at all (one just closed) any process may take the foreground.
    if (!current)
        return SetForegroundWindow(window) && GetForegroundWindow() == window;
    const DWORD other = GetWindowThreadProcessId(current, nullptr), me = GetCurrentThreadId();
    AttachThreadInput(me, other, TRUE);
    SetForegroundWindow(window);
    BringWindowToTop(window);
    SetFocus(window);
    AttachThreadInput(me, other, FALSE);
    return GetForegroundWindow() == window;
}

// Keys go out only while this window is in front (it asks to be), so nothing reaches another program.
bool ProbeKey(HWND window, WORD vk, bool up)
{
    if (!Foreground(window))
        return false;
    INPUT input {};
    input.type = INPUT_KEYBOARD;
    input.ki.wVk = vk;
    input.ki.wScan = static_cast<WORD>(MapVirtualKeyW(vk, MAPVK_VK_TO_VSC));
    input.ki.dwFlags =
        (up ? KEYEVENTF_KEYUP : 0) |
        (vk == VK_INSERT || vk == VK_END || vk == VK_HOME || vk == VK_PRIOR || vk == VK_NEXT ? KEYEVENTF_EXTENDEDKEY
                                                                                             : 0);
    return SendInput(1, &input, sizeof(input)) == 1;
}

static DXGI_SWAP_CHAIN_DESC1 Chain(UINT width, UINT height)
{
    DXGI_SWAP_CHAIN_DESC1 d {};
    d.Width = width;
    d.Height = height;
    d.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    d.SampleDesc.Count = 1;
    d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    d.BufferCount = 3;
    d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    return d;
}

// What loading threads do at a game's start, from its first moment on
static std::atomic<bool> stop { false };
static std::atomic<unsigned> listed { 0 }, made { 0 };
static void ListAdapters()
{
    while (!stop)
    {
        Com<IDXGIFactory4> factory;
        Check(makeFactory(0, __uuidof(IDXGIFactory4), factory.Void()), "a factory on another thread");
        for (UINT i = 0;; ++i)
        {
            Com<IDXGIAdapter1> adapter;
            if (factory->EnumAdapters1(i, adapter.Out()) != S_OK)
                break;
            DXGI_ADAPTER_DESC1 d {};
            Check(adapter->GetDesc1(&d), "an adapter on another thread");
            ++listed;
        }
    }
}
static void MakeDevices(bool twelve)
{
    while (!stop)
    {
        Com<IDXGIFactory4> factory;
        Com<IDXGIAdapter> warp;
        Check(makeFactory(0, __uuidof(IDXGIFactory4), factory.Void()), "a factory on another thread");
        Check(factory->EnumWarpAdapter(__uuidof(IDXGIAdapter), warp.Void()), "WARP on another thread");
        if (twelve)
        {
            Com<ID3D12Device> device;
            Com<ID3D12Fence> fence;
            Check(makeDevice12(warp.p, D3D_FEATURE_LEVEL_11_0, __uuidof(ID3D12Device), device.Void()), "a D3D12 device on another thread");
            Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, __uuidof(ID3D12Fence), fence.Void()), "its fence");
        }
        else
        {
            Com<ID3D11Device> device;
            Com<ID3D11DeviceContext> context;
            Com<ID3D11SamplerState> sampler;
            D3D11_SAMPLER_DESC s {};
            s.Filter = D3D11_FILTER_MIN_MAG_MIP_LINEAR;
            s.AddressU = s.AddressV = s.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
            s.MaxLOD = D3D11_FLOAT32_MAX;
            s.ComparisonFunc = D3D11_COMPARISON_NEVER;
            Check(makeDevice11(warp.p, D3D_DRIVER_TYPE_UNKNOWN, nullptr, 0, nullptr, 0, D3D11_SDK_VERSION, device.Out(), nullptr, context.Out()),
                  "a D3D11 device on another thread");
            Check(device->CreateSamplerState(&s, sampler.Out()), "its sampler");
        }
        ++made;
    }
}

struct Play12
{
    static constexpr UINT N = 3;
    HWND window = nullptr;
    UINT width = 1280, height = 720;
    Com<IDXGIFactory4> factory;
    Com<IDXGIAdapter> warp;
    Com<ID3D12Device> device;
    Com<ID3D12CommandQueue> queue;
    Com<IDXGISwapChain3> chain;
    Com<ID3D12DescriptorHeap> heap;
    Com<ID3D12Resource> buffer[N];
    Com<ID3D12CommandAllocator> allocator[N];
    Com<ID3D12GraphicsCommandList> list;
    Com<ID3D12Fence> fence;
    HANDLE event = nullptr;
    UINT64 value = 0, used[N] {};

    void Wait(UINT64 until)
    {
        if (fence->GetCompletedValue() >= until)
            return;
        Check(fence->SetEventOnCompletion(until, event), "SetEventOnCompletion");
        if (WaitForSingleObject(event, 20000) != WAIT_OBJECT_0)
            Fail("a frame never ended", device->GetDeviceRemovedReason());
    }
    void Idle()
    {
        Check(queue->Signal(fence.p, ++value), "Signal");
        Wait(value);
    }
    void Views()
    {
        const auto step = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
        auto at = heap->GetCPUDescriptorHandleForHeapStart();
        for (UINT i = 0; i < N; ++i, at.ptr += step)
        {
            Check(chain->GetBuffer(i, __uuidof(ID3D12Resource), buffer[i].Void()), "GetBuffer");
            device->CreateRenderTargetView(buffer[i].p, nullptr, at);
        }
    }
    void Swapchain()
    {
        const auto d = Chain(width, height);
        Com<IDXGISwapChain1> one;
        Check(factory->CreateSwapChainForHwnd(queue.p, window, &d, nullptr, nullptr, one.Out()), "CreateSwapChainForHwnd");
        Check(one->QueryInterface(__uuidof(IDXGISwapChain3), chain.Void()), "IDXGISwapChain3");
        Views();
    }
    void Queue()
    {
        D3D12_COMMAND_QUEUE_DESC d {};
        d.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&d, __uuidof(ID3D12CommandQueue), queue.Void()), "CreateCommandQueue");
    }
    void Begin()
    {
        window = Window(int(width), int(height));
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        Check(makeFactory(0, __uuidof(IDXGIFactory4), factory.Void()), "CreateDXGIFactory2");
        Check(factory->EnumWarpAdapter(__uuidof(IDXGIAdapter), warp.Void()), "EnumWarpAdapter");
        Check(makeDevice12(warp.p, D3D_FEATURE_LEVEL_11_0, __uuidof(ID3D12Device), device.Void()), "D3D12CreateDevice");
        Queue();
        D3D12_DESCRIPTOR_HEAP_DESC h {};
        h.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
        h.NumDescriptors = N;
        Check(device->CreateDescriptorHeap(&h, __uuidof(ID3D12DescriptorHeap), heap.Void()), "CreateDescriptorHeap");
        for (auto& a : allocator)
            Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, __uuidof(ID3D12CommandAllocator), a.Void()), "CreateCommandAllocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator[0].p, nullptr, __uuidof(ID3D12GraphicsCommandList), list.Void()),
              "CreateCommandList");
        Check(list->Close(), "Close");
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, __uuidof(ID3D12Fence), fence.Void()), "CreateFence");
        Swapchain();
    }
    void Frame(unsigned n)
    {
        Messages();
        const UINT i = chain->GetCurrentBackBufferIndex();
        Wait(used[i]);
        Check(allocator[i]->Reset(), "Reset");
        Check(list->Reset(allocator[i].p, nullptr), "Reset");
        D3D12_RESOURCE_BARRIER b {};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition.pResource = buffer[i].p;
        b.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        b.Transition.StateBefore = D3D12_RESOURCE_STATE_PRESENT;
        b.Transition.StateAfter = D3D12_RESOURCE_STATE_RENDER_TARGET;
        list->ResourceBarrier(1, &b);
        auto at = heap->GetCPUDescriptorHandleForHeapStart();
        at.ptr += SIZE_T(i) * device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
        const float colour[4] { float(n % 60) / 60.f, .3f, .5f, 1.f };
        list->ClearRenderTargetView(at, colour, 0, nullptr);
        std::swap(b.Transition.StateBefore, b.Transition.StateAfter);
        list->ResourceBarrier(1, &b);
        Check(list->Close(), "Close");
        ID3D12CommandList* lists[] { list.p };
        queue->ExecuteCommandLists(1, lists);
        Check(chain->Present(0, 0), "Present");
        Check(queue->Signal(fence.p, used[i] = ++value), "Signal");
    }
    void Resize(UINT w, UINT h)
    {
        Idle();
        for (auto& b : buffer)
            b.Reset();
        width = w;
        height = h;
        SetWindowPos(window, nullptr, 0, 0, int(w) + 20, int(h) + 50, SWP_NOMOVE | SWP_NOZORDER);
        Messages();
        Check(chain->ResizeBuffers(N, w, h, DXGI_FORMAT_R8G8B8A8_UNORM, 0), "ResizeBuffers");
        Views();
    }
    void Another()   // a swapchain of a new queue, as after a change of the display mode
    {
        Idle();
        for (auto& b : buffer)
            b.Reset();
        chain.Reset();
        Queue();
        Swapchain();
    }
};

struct Play11
{
    HWND window = nullptr;
    Com<IDXGIFactory4> factory;
    Com<IDXGIAdapter> warp;
    Com<ID3D11Device> device;
    Com<ID3D11DeviceContext> context;
    Com<IDXGISwapChain1> chain;
    Com<ID3D11RenderTargetView> view;

    void View()
    {
        Com<ID3D11Texture2D> t;
        Check(chain->GetBuffer(0, __uuidof(ID3D11Texture2D), t.Void()), "GetBuffer");
        Check(device->CreateRenderTargetView(t.p, nullptr, view.Out()), "CreateRenderTargetView");
    }
    void Swapchain()
    {
        const auto d = Chain(1280, 720);
        Check(factory->CreateSwapChainForHwnd(device.p, window, &d, nullptr, nullptr, chain.Out()), "CreateSwapChainForHwnd");
        View();
    }
    void Begin()
    {
        window = Window(1280, 720);
        Check(makeFactory(0, __uuidof(IDXGIFactory4), factory.Void()), "CreateDXGIFactory2");
        Check(factory->EnumWarpAdapter(__uuidof(IDXGIAdapter), warp.Void()), "EnumWarpAdapter");
        Check(makeDevice11(warp.p, D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0, D3D11_SDK_VERSION, device.Out(), nullptr,
                           context.Out()),
              "D3D11CreateDevice");
        Swapchain();
    }
    void Frame(unsigned n)
    {
        Messages();
        const float colour[4] { float(n % 60) / 60.f, .3f, .5f, 1.f };
        context->OMSetRenderTargets(1, &view.p, nullptr);
        context->ClearRenderTargetView(view.p, colour);
        Check(chain->Present(0, 0), "Present");
    }
    void Free()
    {
        ID3D11RenderTargetView* none = nullptr;
        context->OMSetRenderTargets(1, &none, nullptr);
        view.Reset();
        context->Flush();
    }
    void Resize(UINT w, UINT h)
    {
        Free();
        Check(chain->ResizeBuffers(3, w, h, DXGI_FORMAT_R8G8B8A8_UNORM, 0), "ResizeBuffers");
        View();
    }
    void Another()
    {
        Free();
        chain.Reset();
        context->Flush();
        Swapchain();
    }
};

template <typename Play> static void Run(bool leave)
{
    const DWORD wait = DWORD(Number("ACILIS_MS", 0));
    const unsigned times = unsigned(Number("ACILIS_TIMES", 1));
    auto play = std::make_unique<Play>();
    play->Begin();
    const bool menuProbe = Number("ACILIS_MENU_PROBE", 0) != 0;
    if (menuProbe)
    {
        SetForegroundWindow(play->window);
        SetFocus(play->window);
    }
    for (unsigned at = 0; at < 120 * times; ++at)
    {
        play->Frame(at);
        if (wait)
            Sleep(wait);
        if (at % times)
            continue;
        const unsigned n = at / times;
        if (menuProbe && (n == 20 || n == 30 || n == 40 || n == 66 || n == 71 || n == 76))
        {
            Sleep(1100);
            const WORD vk = n == 30 || n == 71 ? VK_F6 : VK_INSERT;
            if constexpr (sizeof(void*) == 4)
            {
                if (!ProbeKey(play->window, vk, false))
                    Fail("WARP window did not receive a key press");
                for (int held = 0; held < 4; ++held)
                {
                    play->Frame(at);
                    Sleep(40);
                }
                if (!ProbeKey(play->window, vk, true))
                    Fail("WARP window did not receive a key release");
            }
            else
                Key(play->window, vk);
        }
        else if (menuProbe && (n == 50 || n == 90))
        {
            Key(play->window, VK_F18);
            Messages();
            if (returnedKeys != (n == 50 ? 1u : 2u))
                Fail("keyboard not returned to synthetic window");
        }
        else if (!menuProbe && (n == 20 || n == 40))
            Key(play->window, VK_INSERT); // the menu, open and closed
        if (n == 60)
            play->Resize(960, 540);
        if (n == 80)
            play->Resize(1600, 900);
        if (n == 100)
        {
            if (leave)
            {
                std::printf("  left in the middle of play\n");
                std::fflush(stdout);
                std::exit(0); // static destructors and DLL_PROCESS_DETACH run, nothing was released
            }
            play->Another();
        }
    }
    if constexpr (requires { play->Idle(); })
        play->Idle();
    const auto window = play->window;
    play.reset();
    DestroyWindow(window);
    Messages();
}

// ACILIS_DEBUG=1: the D3D12 debug layer watches every device of the program, OptiScaler's own too (2: on the GPU's side as well)
static void Debug(int level)
{
    Com<ID3D12Debug1> debug;
    const auto get = reinterpret_cast<PFN_D3D12_GET_DEBUG_INTERFACE>(GetProcAddress(GetModuleHandleW(L"d3d12.dll"), "D3D12GetDebugInterface"));
    Check(get ? get(__uuidof(ID3D12Debug1), debug.Void()) : E_NOINTERFACE, "the D3D12 debug layer");
    debug->EnableDebugLayer();
    debug->SetEnableGPUBasedValidation(level > 1);
}

static int Child(const std::string& what)
{
    SetUnhandledExceptionFilter(Crash);
    Load();
    if (const int level = Number("ACILIS_DEBUG", 0))
        Debug(level);
    std::vector<std::thread> others;
    if (what == "threads")
    {
        others.emplace_back(ListAdapters);
        others.emplace_back(MakeDevices, true);
        others.emplace_back(MakeDevices, false);
    }
    if (what == "dx11" || what == "leave11")
        Run<Play11>(what == "leave11");
    else
        Run<Play12>(what == "leave");
    stop = true;
    for (auto& t : others)
        t.join();
    std::printf("  ended, %u adapters listed and %u devices made on other threads\n", listed.load(), made.load());
    return 0;
}

// The errors of the last start, as OptiScaler.log has them; how many of them say that a hook is missing
static int Errors()
{
    std::ifstream log((Folder() + L"\\OptiScaler.log").c_str());
    std::string line;
    int shown = 0, hooks = 0;
    while (std::getline(log, line))
    {
        const bool hook = line.find("DetourTransactionCommit error") != std::string::npos ||
                          (line.find("Failed to") != std::string::npos &&
                           (line.find("hook") != std::string::npos || line.find("detour") != std::string::npos));
        hooks += hook;
        if ((hook || line.find("[E]") != std::string::npos) && shown++ < 6)
            std::printf("  log: %.200s\n", line.c_str());
    }
    return hooks;
}

// What the debug layers say (OutputDebugString of any process of this session), each kind of message once with its count
struct Listener
{
    HANDLE ready = CreateEventW(nullptr, FALSE, FALSE, L"DBWIN_BUFFER_READY"), data = CreateEventW(nullptr, FALSE, FALSE, L"DBWIN_DATA_READY");
    HANDLE map = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, 4096, L"DBWIN_BUFFER");
    const char* view = map ? static_cast<const char*>(MapViewOfFile(map, FILE_MAP_READ, 0, 0, 4096)) : nullptr;
    std::map<std::string, std::pair<int, std::string>> said;
    std::atomic<bool> enough { false };
    std::thread thread;
    Listener() : thread([this] { Listen(); }) {}
    void Listen()
    {
        if (!ready || !data || !view)
            return;
        while (!enough)
        {
            SetEvent(ready);
            if (WaitForSingleObject(data, 200) != WAIT_OBJECT_0)
                continue;
            const std::string text(view + 4, strnlen(view + 4, 4091));
            if (text.rfind("D3D12", 0) && text.rfind("D3D11", 0) && text.rfind("DXGI", 0) && text.rfind("ID3D", 0))
                continue;
            const auto id = text.rfind("[ ");   // "[ STATE_CREATION ERROR #123: NAME]"
            auto& one = said[id == std::string::npos ? text.substr(0, 60) : text.substr(id)];
            if (!one.first++)
                one.second = text;
        }
    }
    int Report()
    {
        enough = true;
        thread.join();
        int errors = 0;
        for (const auto& [id, one] : said)
        {
            // MISCELLANEOUS ERROR #80 of DXGI: a software adapter has no output of its own, so GetContainingOutput finds none.
            // STATE_CREATION WARNING #0: what a game that ends without releasing anything leaves behind.
            const bool known = id.find("MISCELLANEOUS ERROR #80") != std::string::npos || id.find("STATE_CREATION WARNING #0") != std::string::npos;
            errors += !known && (id.find("ERROR") != std::string::npos || id.find("CORRUPTION") != std::string::npos ||
                                 one.second.find("Removing Device") != std::string::npos);
            std::printf("  layer%s, %d times: %.900s\n", known ? " (known)" : "", one.first, one.second.c_str());
        }
        return errors;
    }
};

int main(int argc, char** argv)
{
    if (argc == 3 && !std::strcmp(argv[1], "--child"))
        return Child(argv[2]);
    if (argc < 3)
        return 2;
    wchar_t self[MAX_PATH] {};
    GetModuleFileNameW(nullptr, self, MAX_PATH);
    int failed = 0;
    for (int k = 2; k < argc; ++k)
    {
        const std::string all = argv[k], what = all.substr(0, all.find(':'));
        const int times = std::atoi(all.find(':') == std::string::npos ? argv[1] : all.c_str() + all.find(':') + 1);
        for (int i = 0; i < times; ++i)
        {
            std::wstring command = L"\"" + std::wstring(self) + L"\" --child " + std::wstring(what.begin(), what.end());
            const auto listener = Number("ACILIS_DEBUG", 0) ? std::make_unique<Listener>() : nullptr;
            STARTUPINFOW s { sizeof(s) };
            PROCESS_INFORMATION p {};
            const auto began = GetTickCount64();
            if (!CreateProcessW(nullptr, command.data(), nullptr, nullptr, FALSE, 0, nullptr, nullptr, &s, &p))
                return 2;
            DWORD code = 0;
            if (WaitForSingleObject(p.hProcess, DWORD(Number("ACILIS_LIMIT", 120)) * 1000) != WAIT_OBJECT_0)
            {
                TerminateProcess(p.hProcess, 0xDEAD);
                WaitForSingleObject(p.hProcess, 10000);
            }
            GetExitCodeProcess(p.hProcess, &code);
            CloseHandle(p.hProcess);
            CloseHandle(p.hThread);
            const int hooks = Errors(), errors = listener ? listener->Report() : 0;
            const bool good = !code && !hooks && !errors;
            std::printf("%s %s %d: exit code 0x%08lX, %d hooks missing, %.1f s\n", good ? "PASS" : "FAIL", what.c_str(), i + 1, code, hooks,
                        double(GetTickCount64() - began) / 1000.);
            std::fflush(stdout);
            failed += !good;
        }
    }
    std::printf(failed ? "FAILED: %d\n" : "PASS acilis217: every start ended with 0\n", failed);
    return failed ? 1 : 0;
}
