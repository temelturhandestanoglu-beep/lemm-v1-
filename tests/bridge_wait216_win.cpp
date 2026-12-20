// x86 MSVC. Exercise the production Stage, not the proxy entry points. No hook, host, Present or game.
// Measure CPU wall time around Capture (through unlock), never infer physical GPU or input latency.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define UNICODE
#define _UNICODE
#include "../tools/dx9-x86/proxy.cpp"
#include <array>
#include <cstdlib>
#pragma comment(lib, "d3d9.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "dxguid.lib")

namespace
{
using Stage = D3D9::Stage;
constexpr unsigned Warm = 12, Samples = 120;
using Times = std::array<double, Samples>;

void Require(bool ok, const char* what)
{
    if (!ok)
    {
        std::fprintf(stderr, "FAIL DX9Wait216 %s\n", what);
        std::exit(1);
    }
}
#define CHECK_API(expr) Require(SUCCEEDED(expr), #expr)

LONGLONG Tick()
{
    LARGE_INTEGER v {};
    Require(QueryPerformanceCounter(&v) != 0, "QPC");
    return v.QuadPart;
}

void Report(Times t, UINT width, UINT height, const char* label)
{
    std::sort(t.begin(), t.end());
    std::printf("DX9Wait216 %ux%u %s n=%u p50_us=%.3f p95_us=%.3f max_us=%.3f\n", width, height, label, Samples,
                t[(Samples - 1) / 2], t[(Samples * 95 + 99) / 100 - 1], t.back());
}

void Run(IDirect3D9* api, HWND window, UINT width, UINT height, double us)
{
    D3DPRESENT_PARAMETERS pp {};
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_COPY;
    pp.BackBufferFormat = D3DFMT_A8R8G8B8;
    pp.BackBufferWidth = width;
    pp.BackBufferHeight = height;
    pp.hDeviceWindow = window;
    ComPtr<IDirect3DDevice9> game;
    CHECK_API(
        api->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, window, D3DCREATE_SOFTWARE_VERTEXPROCESSING, &pp, &game));
    ComPtr<IDirect3DSurface9> back, upload;
    CHECK_API(game->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back));
    CHECK_API(game->CreateOffscreenPlainSurface(width, height, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &upload, nullptr));
    Stage staged, direct;
    for (auto* s : { &staged, &direct })
    {
        Require(s->Make(game.Get(), width, height, D3DFMT_A8R8G8B8, true), "make shared-memory stage");
        s->width = width;
        s->height = height;
        s->format = D3DFMT_A8R8G8B8;
        s->route = s == &direct ? Stage::Route::Probe : Stage::Route::Staged;
    }

    std::vector<uint32_t> pixels(size_t(width) * height);
    const auto fill = [&](UINT frame)
    {
        D3DLOCKED_RECT r {};
        CHECK_API(upload->LockRect(&r, nullptr, 0));
        Require(r.pBits && r.Pitch >= int(width * 4), "upload pitch");
        for (UINT y = 0; y < height; ++y)
        {
            auto* row = pixels.data() + size_t(y) * width;
            for (UINT x = 0; x < width; ++x)
                row[x] = (x * 2654435761u) ^ (y * 40503u) ^ (frame * 97781173u);
            std::memcpy(static_cast<BYTE*>(r.pBits) + size_t(y) * r.Pitch, row, width * 4);
        }
        CHECK_API(upload->UnlockRect());
    };
    // Real, ordinary D3D9 surfaces. Only the proxy's private surfaces may change before
    // the previous host reply. The CPU bridge fixture separately exercises actual ACK ordering.
    Require(staged.overlap, "default overlap on the shared-memory stage");
    constexpr unsigned EarlyFrames = 8;
    const size_t bytes = pixels.size() * sizeof(uint32_t);
    std::memset(staged.view, 0, bytes);
    for (unsigned frame = 1; frame <= EarlyFrames; ++frame)
    {
        const auto previous = pixels;
        fill(frame);
        CHECK_API(game->UpdateSurface(upload.Get(), nullptr, back.Get(), nullptr));
        staged.BeginRead(game.Get(), back.Get());
        Require(staged.early.attempted && staged.early.ready, "private readback");
        Require(!std::memcmp(staged.view, previous.data(), bytes), "mapping overwritten before ACK");
        Require(staged.Capture(game.Get(), back.Get(), nullptr, nullptr, window), "finish private readback");
        staged.early = {};
        Require(!std::memcmp(staged.view, pixels.data(), bytes), "stale staged frame");
    }
    std::printf("PASS DX9 overlap %ux%u: %u current frames and previous mapping verified\n", width, height, EarlyFrames);

    Times base {}, candidate {}, paired {};
    for (unsigned frame = 0; frame < Warm + Samples; ++frame)
    {
        fill(frame);
        for (unsigned pass = 0; pass < 2; ++pass)
        {
            const bool test = ((frame + pass) & 1) != 0;
            auto& s = test ? direct : staged;
            // Repeat the same upload for each path. GPU work still pending at entry is part of the wall time.
            CHECK_API(game->UpdateSurface(upload.Get(), nullptr, back.Get(), nullptr));
            const auto begin = Tick();
            const bool ok = s.Capture(game.Get(), back.Get(), nullptr, nullptr, window);
            const auto end = Tick();
            Require(ok && end >= begin, "capture");
            Require(!std::memcmp(s.view, pixels.data(), pixels.size() * 4), "full frame mismatch");
            if (test && s.route != Stage::Route::Direct)
            {
                std::printf("DX9Wait216 %ux%u direct unavailable at frame=%u, staged fallback verified, no timing\n",
                            width, height, frame);
                direct.Release();
                staged.Release();
                return;
            }
            if (frame >= Warm)
                (test ? candidate : base)[frame - Warm] = double(end - begin) * us;
        }
    }

    // Force a real partial destination immediately after direct reads. Preserve all untouched pixels.
    const auto old = pixels;
    fill(Warm + Samples);
    CHECK_API(game->UpdateSurface(upload.Get(), nullptr, back.Get(), nullptr));
    RECT client {};
    Require(GetClientRect(window, &client) && client.right >= 2 && client.bottom >= 2, "client rect");
    const RECT dst { 0, 0, client.right / 2, client.bottom / 2 };
    const RECT src { 0, 0, MulDiv(dst.right, width, client.right), MulDiv(dst.bottom, height, client.bottom) };
    Require(direct.Capture(game.Get(), back.Get(), &src, &dst, window) && direct.route == Stage::Route::Staged,
            "restore partial destination");
    for (UINT y = 0; y < height; ++y)
        for (UINT x = 0; x < width; ++x)
        {
            const auto i = size_t(y) * width + x;
            const auto expected = x < UINT(src.right) && y < UINT(src.bottom) ? pixels[i] : old[i];
            Require(static_cast<const uint32_t*>(direct.view)[i] == expected, "partial frame mismatch");
        }
    for (unsigned i = 0; i < Samples; ++i)
        paired[i] = base[i] - candidate[i];
    Report(base, width, height, "staged");
    Report(candidate, width, height, "direct");
    Report(paired, width, height, "staged_minus_direct");
    direct.Release();
    staged.Release();
}
} // namespace

int main()
{
    static_assert(sizeof(void*) == 4, "Run in the x86 tools environment");
    LARGE_INTEGER f {};
    Require(QueryPerformanceFrequency(&f) && f.QuadPart > 0, "clock frequency");
    hostFolder = std::filesystem::temp_directory_path() / (L"DX9Wait216-" + std::to_wstring(GetCurrentProcessId()));
    Require(std::filesystem::create_directory(hostFolder), "isolated stage log directory");
    auto window = CreateWindowExW(0, L"STATIC", L"DX9Wait216", WS_POPUP, 0, 0, 640, 360, nullptr, nullptr,
                                  GetModuleHandleW(nullptr), nullptr);
    Require(window != nullptr, "window");
    ComPtr<IDirect3D9> api;
    api.Attach(Direct3DCreate9(D3D_SDK_VERSION));
    Require(api != nullptr, "Direct3DCreate9");
    D3DADAPTER_IDENTIFIER9 id {};
    CHECK_API(api->GetAdapterIdentifier(D3DADAPTER_DEFAULT, 0, &id));
    std::printf("DX9Wait216 x86 D3D9 adapter=%s, synthetic Capture wall times, AB/BA\n", id.Description);
    Run(api.Get(), window, 2560, 1440, 1000000. / double(f.QuadPart));
    Run(api.Get(), window, 3840, 2160, 1000000. / double(f.QuadPart));
    api.Reset();
    DestroyWindow(window);
    std::filesystem::remove(hostFolder / LogName);
    std::filesystem::remove(hostFolder);
}
