// x86. A real D3D9 client of the installed proxy. No injected test hooks or stand-in host.
// QPC measures the application's Present and gaps in input. A bridge ACK is not an NR result.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d9.h>
#include <wrl/client.h>
#include "../../tools/dx9-x86/dx9_wire.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <vector>

using Microsoft::WRL::ComPtr;
using namespace dx9wire;
static_assert(sizeof(void*) == 4, "Build the test with the x86 compiler");

namespace
{
void Require(bool ok, const char* where, HRESULT hr = S_OK)
{
    if (!ok)
    {
        std::fprintf(stderr, "FAIL %s hr=%08lx\n", where, hr);
        std::exit(1);
    }
}

void Check(HRESULT result, const char* where)
{
    Require(SUCCEEDED(result), where, result);
}

int64_t Now()
{
    LARGE_INTEGER t {};
    QueryPerformanceCounter(&t);
    return Microseconds(t.QuadPart);
}

// UTC FILETIME allows the external observer to order these two test events
// with both process exit times, even if stdout is drained after they exit.
unsigned long long UtcTicks()
{
    FILETIME t {};
    GetSystemTimeAsFileTime(&t);
    return (static_cast<unsigned long long>(t.dwHighDateTime) << 32) | t.dwLowDateTime;
}

void Pump()
{
    MSG msg {};
    while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE))
    {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
}

struct Mode
{
    UINT w, h;
    D3DFORMAT format;
    BOOL windowed;
};

constexpr auto bgra = D3DFMT_A8R8G8B8, bgrx = D3DFMT_X8R8G8B8;
constexpr Mode modes[] {
    { 1024, 768, bgra, TRUE }, { 1920, 1080, bgrx, TRUE }, { 2560, 1440, bgra, FALSE },
    { 2560, 1440, bgra, FALSE }, { 1920, 1080, bgra, TRUE }, { 1024, 768, bgrx, TRUE },
    { 1920, 1080, bgra, TRUE }, { 1024, 768, bgra, TRUE }, { 1024, 768, bgrx, TRUE }
};

D3DPRESENT_PARAMETERS Params(HWND window, Mode m)
{
    D3DPRESENT_PARAMETERS p {};
    p.hDeviceWindow = window;
    p.BackBufferWidth = m.w;
    p.BackBufferHeight = m.h;
    p.BackBufferFormat = m.format;
    p.BackBufferCount = 1;
    p.SwapEffect = D3DSWAPEFFECT_DISCARD;
    p.Windowed = m.windowed;
    p.PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
    return p;
}
} // namespace

#ifdef DX9_TEST_COUNTERS
#include "dx9_resources222.h"
#endif

int wmain(int argc, wchar_t** argv)
{
    setvbuf(stdout, nullptr, _IONBF, 0);
    const bool ex = argc > 1 && !wcscmp(argv[1], L"ex");
    const unsigned count = argc > 2 ? _wtoi(argv[2]) : 8;
    const unsigned rounds = argc > 3 ? _wtoi(argv[3]) : 1;
    Require(count >= 3 && count <= 1200 && rounds && rounds <= 100, "test length");
    const auto dll = std::filesystem::current_path() / L"d3d9.dll";
    const HMODULE bridge = LoadLibraryW(dll.c_str());
    Require(bridge != nullptr, "installed d3d9.dll");
    const auto read = reinterpret_cast<void(WINAPI*)(ProxyStatus*)>(GetProcAddress(bridge, "OptiScalerX86Status"));
    Require(read != nullptr, "proxy status export");
    auto status = [&]
    {
        ProxyStatus s {};
        read(&s);
        Require(!s.disabled && !s.unhooked && !s.faults && s.hostStarts <= 1, "host disabled, unhooked or restarted");
        return s;
    };
    const HWND window = CreateWindowW(L"STATIC", L"CoD2 DX9 bridge reset test", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                                      10, 10, 800, 600, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    Require(window != nullptr, "game window");
    Pump();
    ComPtr<IDirect3D9> api;
    ComPtr<IDirect3D9Ex> apiEx;
    ComPtr<IDirect3DDevice9> base;
    ComPtr<IDirect3DDevice9Ex> extended;
    auto params = Params(window, modes[0]);
    constexpr DWORD flags = D3DCREATE_SOFTWARE_VERTEXPROCESSING | D3DCREATE_FPU_PRESERVE;
    if (ex)
    {
        auto create = reinterpret_cast<decltype(&Direct3DCreate9Ex)>(GetProcAddress(bridge, "Direct3DCreate9Ex"));
        Require(create != nullptr, "Direct3DCreate9Ex export");
        Check(create(D3D_SDK_VERSION, &apiEx), "Direct3DCreate9Ex");
        Check(apiEx->CreateDeviceEx(0, D3DDEVTYPE_HAL, window, flags, &params, nullptr, &extended), "CreateDeviceEx");
    }
    else
    {
        auto create = reinterpret_cast<decltype(&Direct3DCreate9)>(GetProcAddress(bridge, "Direct3DCreate9"));
        Require(create != nullptr, "Direct3DCreate9 export");
        api.Attach(create(D3D_SDK_VERSION));
        Require(api.Get() != nullptr, "Direct3DCreate9");
        Check(api->CreateDevice(0, D3DDEVTYPE_HAL, window, flags, &params, &base), "CreateDevice");
    }
    IDirect3DDevice9* device = ex ? extended.Get() : base.Get();
    auto reset = [&](D3DPRESENT_PARAMETERS& p) { return ex ? extended->ResetEx(&p, nullptr) : device->Reset(&p); };
    auto describe = [&](Mode m)
    {
        ComPtr<IDirect3DSurface9> back;
        Check(device->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back), "GetBackBuffer");
        D3DSURFACE_DESC d {};
        Check(back->GetDesc(&d), "GetDesc");
        Require(d.Width == m.w && d.Height == m.h && d.Format == m.format, "real D3D9 buffer mismatch");
    };
    unsigned serial = 0;
    auto present = [&]
    {
        Pump();
        ++serial;
        const auto color = D3DCOLOR_XRGB(48 + serial * 31 % 192, 32 + serial * 7 % 192, 127);
        Check(device->Clear(0, nullptr, D3DCLEAR_TARGET, color, 1, 0), "Clear");
        const auto begin = Now();
        Check(ex ? extended->PresentEx(nullptr, nullptr, nullptr, nullptr, 0)
                 : device->Present(nullptr, nullptr, nullptr, nullptr), "Present");
        return begin;
    };
    const auto until = GetTickCount64() + 60000;
    for (;;)
    {
        present();
        if (status().bridged >= 2)
            break;
        Require(GetTickCount64() < until, "host did not present");
        Sleep(10);
    }
    const auto warm = status();
    Require((warm.state & StateHooked) && warm.hostStarts == 1, "wrapped host");
    const unsigned initial = warm.bridged + unsigned(ex); // Ex run allows one posted, uncollected frame.
    std::printf("DX9 pid=%lu ex=%u ready=%u native_startup=%u\n", GetCurrentProcessId(), unsigned(ex), warm.bridged,
                warm.native);
    std::vector<int64_t> samples;
    int64_t last = Now();
    for (unsigned stage = 0; stage < rounds * ARRAYSIZE(modes); ++stage)
    {
        const auto mode = modes[stage % ARRAYSIZE(modes)];
        int64_t resetUs = 0;
        if (stage)
        {
            if (stage % ARRAYSIZE(modes) == 4)
            {
                const auto before = status();
                ShowWindow(window, SW_MINIMIZE);
                Pump();
                ShowWindow(window, SW_RESTORE);
                Pump();
                Require(status().bridged == before.bridged, "phantom ACK during input gap");
            }
            const auto begin = Now();
            if (stage % ARRAYSIZE(modes) == 5)
            {
                auto bad = Params(window, mode);
                bad.BackBufferCount = 100; // Above D3DPRESENT_BACK_BUFFERS_MAX(_EX).
                Require(FAILED(reset(bad)), "invalid reset accepted");
            }
            auto next = Params(window, mode);
            Check(reset(next), "Reset/ResetEx");
            resetUs = Now() - begin;
            Require(next.Windowed == mode.windowed && next.PresentationInterval == D3DPRESENT_INTERVAL_IMMEDIATE,
                    "requested interval/window mode overwritten");
            Require(status().bridged == initial + samples.size(), "undrained previous frame or duplicate ACK");
            Pump();
        }
#ifdef DX9_TEST_COUNTERS
        if (stage % ARRAYSIZE(modes) == 0)
            ObserveBoundary(stage / ARRAYSIZE(modes));
#endif
        describe(mode);
        const auto start = status();
        int64_t first = 0, firstAck = 0;
        unsigned fg = 0;
        for (unsigned j = 0; j < count; ++j)
        {
            const auto begin = present();
            const auto end = Now();
            const auto s = status();
            samples.push_back(end - begin);
            if (!j)
                first = begin;
            if (!firstAck && s.bridged > start.bridged + unsigned(ex && stage == 0))
                firstAck = end;
            Require(s.native == warm.native && s.width == mode.w && s.height == mode.h && (s.state & StateHooked),
                    "native fallback, unhooked or wrong dimensions");
            Require(s.bridged == initial + samples.size() - unsigned(ex), "missing or duplicated ACK");
            Require(s.transport == unsigned(Transport::SharedMemory) ||
                    (ex && s.transport == unsigned(Transport::SharedTexture)), "unexpected transport");
            if ((s.state & StateFrameGen) && (!ex || j))
                ++fg;
        }
        const auto now = status();
        Require(firstAck >= first, "no acknowledged input in this generation");
        std::printf("DX9 generation=%u size=%ux%u format=%u transport=%u reset_us=%lld input_gap_us=%lld "
                    "first_ack_us=%lld frames=%u fg_flagged=%u\n", stage + 1, mode.w, mode.h, unsigned(mode.format),
                    now.transport, resetUs, first - last, firstAck - first, count, fg);
        last = Now();
    }
    params = Params(window, modes[0]);
    Check(reset(params), "drain final generation");
    const auto done = status();
    Require(done.bridged == initial + samples.size() && done.native == warm.native, "incorrect final frame count");
#ifdef DX9_TEST_COUNTERS
    ObserveBoundary(rounds);
#endif
    std::printf("DX9 drained=%u utc_filetime=%llu\n", done.bridged, UtcTicks());
    std::sort(samples.begin(), samples.end());
    auto p = [&](unsigned percent) { return samples[(samples.size() * percent + 99) / 100 - 1]; };
    auto above = [&](int64_t us) { return unsigned(samples.end() - std::upper_bound(samples.begin(), samples.end(), us)); };
    std::printf("PASS DX9 bridge stages=%u frames=%u native_after_startup=%u host_starts=%u "
                "present_us max=%lld p95=%lld p99=%lld above_33.3ms=%u above_50ms=%u above_100ms=%u\n",
                unsigned(ARRAYSIZE(modes) * rounds), unsigned(samples.size()), done.native - warm.native, done.hostStarts,
                p(100), p(95), p(99), above(33300), above(50000), above(100000));
    // Ordinary client shutdown. The installed bridge owns its job and pipe,
    // so this is not an injected Quit request to the host.
    std::printf("DX9 shutdown utc_filetime=%llu\n", UtcTicks());
    extended.Reset();
    base.Reset();
    DestroyWindow(window);
    return 0;
}
