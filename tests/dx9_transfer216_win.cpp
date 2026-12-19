// Baseline: x86 plain D3D9 and x64 D3D11 WARP time the four operations measured in Transfer216.h.
// x86 also compares the packed CPU copy with SSE2 streaming stores in alternating AB/BA order.
// Separate x86 probe: can a D3D9 or D3D9Ex system-memory texture receive the frame in the section itself?
// A rejected candidate has no timing result. Setup and verification are outside all timings.
// Synthetic load, independent processes, no game, Present, existing queue load or interprocess timing.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <wrl/client.h>
#include "../tools/dx9-x86/GpuCopy213.h"
#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <numeric>
#include <vector>
#ifdef _WIN64
#include <d3d11.h>
#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")
#else
#include <d3d9.h>
#include <emmintrin.h>
#pragma comment(lib, "d3d9.lib")
#pragma comment(lib, "user32.lib")
#endif

namespace
{
using Microsoft::WRL::ComPtr;
constexpr unsigned Warm = 12, Rounds = 120;

void Check(HRESULT hr, const char* where)
{
    if (FAILED(hr))
    {
        std::fprintf(stderr, "FAIL DX9Transfer216 %s hr=%08lx\n", where, static_cast<unsigned long>(hr));
        std::exit(1);
    }
}
#define VERIFY_CALL(call) Check((call), #call)

LONGLONG Now()
{
    LARGE_INTEGER q {};
    if (!QueryPerformanceCounter(&q))
        Check(E_FAIL, "QPC unavailable");
    return q.QuadPart;
}

struct Samples
{
    std::array<double, Rounds> us {};
    void Add(unsigned i, LONGLONG a, LONGLONG b, double tickUs)
    {
        if (b < a)
            Check(E_FAIL, "non-monotonic QPC");
        if (i >= Warm)
            us[i - Warm] = double(b - a) * tickUs;
    }

    void Print(const char* name, UINT w, UINT h)
    {
        std::sort(us.begin(), us.end());
        const double mean = std::accumulate(us.begin(), us.end(), 0.) / Rounds;
        const auto over = std::count_if(us.begin(), us.end(), [](double v) { return v > 1000.; });
        std::printf("DX9Transfer216 %ux%u %s n=%u p50_us=%.3f p95_us=%.3f avg_us=%.3f max_us=%.3f over1ms=%u\n", w, h,
                    name, Rounds, us[(Rounds + 1) / 2 - 1], us[(Rounds * 95 + 99) / 100 - 1], mean, us.back(),
                    unsigned(over));
    }
};

struct Section
{
    dx9wire::Handle mapping;
    BYTE* view;
    explicit Section(DWORD size)
        : mapping(CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, size, nullptr)),
          view(mapping ? static_cast<BYTE*>(MapViewOfFile(mapping.value, FILE_MAP_WRITE, 0, 0, size)) : nullptr)
    {
        if (!view)
            Check(E_FAIL, "file mapping");
    }
    ~Section() { UnmapViewOfFile(view); }
};

void Verify(const void* data, UINT pitch, const void* expected, UINT row, UINT h, unsigned iteration)
{
    if (!data || pitch < row)
        Check(E_FAIL, "invalid readback pointer or pitch");
    for (UINT y = 0; y < h; ++y)
        if (std::memcmp(static_cast<const BYTE*>(data) + size_t(y) * pitch,
                        static_cast<const BYTE*>(expected) + size_t(y) * row, row) != 0)
        {
            std::fprintf(stderr, "FAIL DX9Transfer216 frame=%u row=%u bytes differ\n", iteration, y);
            std::exit(2);
        }
}

#ifdef _WIN64
void Run(ID3D11Device* device, ID3D11DeviceContext* ctx, UINT w, UINT h, double tickUs)
#else
// Test only. Full cache lines to a section aligned to 64 bytes. The locked source can have
// padding or unaligned rows. Include the store fence in the timing before exposing the bytes.
void StreamRows(BYTE* dst, const void* src, UINT row, UINT height, UINT pitch)
{
    for (UINT y = 0; y < height; ++y)
    {
        const auto* in = static_cast<const BYTE*>(src) + size_t(y) * pitch;
        auto* out = dst + size_t(y) * row;
        for (UINT x = 0; x < row; x += 64)
        {
            const auto* v = reinterpret_cast<const __m128i*>(in + x);
            auto* d = reinterpret_cast<__m128i*>(out + x);
            const auto a = _mm_loadu_si128(v);
            const auto b = _mm_loadu_si128(v + 1);
            const auto c = _mm_loadu_si128(v + 2);
            const auto e = _mm_loadu_si128(v + 3);
            _mm_stream_si128(d, a);
            _mm_stream_si128(d + 1, b);
            _mm_stream_si128(d + 2, c);
            _mm_stream_si128(d + 3, e);
        }
    }
    _mm_sfence();
}

void Run(IDirect3DDevice9* device, UINT w, UINT h, double tickUs, const char* direct = nullptr)
#endif
{
    const UINT row = w * 4;
    Section section(row * h);
    unsigned frames = Warm + Rounds;
    std::vector<uint32_t> pixels(size_t(w) * h);
    for (UINT y = 0; y < h; ++y)
        for (UINT x = 0; x < w; ++x)
            pixels[size_t(y) * w + x] = (x * 2654435761u) ^ (y * 40503u) ^ 0xff000000u;
#ifdef _WIN64
    ComPtr<ID3D11Texture2D> target, staging;
    D3D11_TEXTURE2D_DESC desc {};
    desc.Width = w;
    desc.Height = h;
    desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
    desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    desc.Usage = D3D11_USAGE_DEFAULT;
    desc.BindFlags = D3D11_BIND_RENDER_TARGET;
    VERIFY_CALL(device->CreateTexture2D(&desc, nullptr, &target));
    desc.Usage = D3D11_USAGE_STAGING;
    desc.BindFlags = 0;
    desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    VERIFY_CALL(device->CreateTexture2D(&desc, nullptr, &staging));
    Samples submit;
#else
    // Release both COM views of the caller-owned memory before unmapping the section.
    ComPtr<IDirect3DTexture9> texture, wrapped;
    ComPtr<IDirect3DSurface9> target, upload, staging;
    const auto rejected = [&](HRESULT hr, const char* step, unsigned frame = 0)
    {
        if (SUCCEEDED(hr))
            return false;
        if (!direct)
            Check(hr, step); // The existing plain D3D9 baseline is mandatory.
        std::printf("RESULT DX9Transfer216 %s %ux%u direct rejected: %s hr=0x%08lx frame=%u (no timing)\n", direct, w,
                    h, step, static_cast<unsigned long>(hr), frame);
        return true;
    };
    if (rejected(
            device->CreateTexture(w, h, 1, D3DUSAGE_RENDERTARGET, D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, &texture, nullptr),
            "create target") ||
        rejected(texture->GetSurfaceLevel(0, &target), "get target surface") ||
        rejected(device->CreateOffscreenPlainSurface(w, h, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &upload, nullptr),
                 "create upload"))
        return;
    if (direct)
    {
        HANDLE address = section.view;
        if (rejected(device->CreateTexture(w, h, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &wrapped, &address),
                     "CreateTexture") ||
            rejected(wrapped->GetSurfaceLevel(0, &staging), "GetSurfaceLevel"))
            return;
    }
    else
        VERIFY_CALL(device->CreateOffscreenPlainSurface(w, h, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &staging, nullptr));
    Samples read, lock, copy, stream;
    const bool compare = !direct && IsProcessorFeaturePresent(PF_XMMI64_INSTRUCTIONS_AVAILABLE) &&
                         (reinterpret_cast<uintptr_t>(section.view) & 63u) == 0 && row % 64 == 0;
    if (compare)
        frames *= 2;
    else if (!direct)
        std::printf("RESULT DX9Transfer216 %ux%u SSE2 copy skipped: feature or alignment unavailable\n", w, h);
#endif
    for (unsigned i = 0; i < frames; ++i)
    {
        // Every scanline changes on every iteration. A stale transfer must fail the byte check.
        for (UINT y = 0; y < h; ++y)
            pixels[size_t(y) * w + (y * 13 + i * 17) % w] ^= (0x11223344u + i);
#ifdef _WIN64
        std::memcpy(section.view, pixels.data(), size_t(row) * h);
        const auto a = Now();
        ctx->UpdateSubresource(target.Get(), 0, nullptr, section.view, row, 0);
        const auto b = Now();
        submit.Add(i, a, b, tickUs);
        // This wait belongs only to validation. Submit time stops before the staging copy.
        ctx->CopyResource(staging.Get(), target.Get());
        D3D11_MAPPED_SUBRESOURCE mapped {};
        VERIFY_CALL(ctx->Map(staging.Get(), 0, D3D11_MAP_READ, 0, &mapped));
        Verify(mapped.pData, mapped.RowPitch, pixels.data(), row, h, i);
        ctx->Unmap(staging.Get(), 0);
#else
        D3DLOCKED_RECT to {}, from {};
        if (rejected(upload->LockRect(&to, nullptr, 0), "lock upload", i))
            return;
        if (!to.pBits || to.Pitch < int(row))
        {
            if (!rejected(upload->UnlockRect(), "unlock invalid upload", i))
                rejected(E_FAIL, "upload pointer or pitch", i);
            return;
        }
        for (UINT y = 0; y < h; ++y)
            std::memcpy(static_cast<BYTE*>(to.pBits) + size_t(y) * to.Pitch, pixels.data() + size_t(y) * w, row);
        if (rejected(upload->UnlockRect(), "unlock upload", i) ||
            rejected(device->UpdateSurface(upload.Get(), nullptr, target.Get(), nullptr), "UpdateSurface", i))
            return;
        if (direct)
        {
            const auto begin = Now();
            const HRESULT hr = device->GetRenderTargetData(target.Get(), staging.Get());
            const auto end = Now();
            if (rejected(hr, "GetRenderTargetData", i))
                return;
            // A LockRect that materializes the pixels would conceal stale data from a lock-free reader.
            if (std::memcmp(section.view, pixels.data(), size_t(row) * h) != 0)
            {
                rejected(E_FAIL, "stale or different bytes before LockRect", i);
                return;
            }
            if (rejected(staging->LockRect(&from, nullptr, D3DLOCK_READONLY), "LockRect", i))
                return;
            const bool aliases = from.pBits == section.view && from.Pitch == int(row);
            if (rejected(staging->UnlockRect(), "UnlockRect", i))
                return;
            if (!aliases || std::memcmp(section.view, pixels.data(), size_t(row) * h) != 0)
            {
                rejected(E_FAIL, aliases ? "different bytes after UnlockRect" : "pointer or pitch mismatch", i);
                return;
            }
            read.Add(i, begin, end, tickUs);
            continue;
        }
        // One fresh GPU readback per copy, using exactly the same surface and mapped section.
        // A different pattern on every frame prevents one arm from inheriting the other's result.
        const unsigned sample = compare ? i / 2 : i;
        const bool streaming = compare && ((i ^ sample) & 1u);
        const auto a = Now();
        VERIFY_CALL(device->GetRenderTargetData(target.Get(), staging.Get()));
        const auto b = Now();
        VERIFY_CALL(staging->LockRect(&from, nullptr, D3DLOCK_READONLY));
        const auto c = Now();
        if (!from.pBits || from.Pitch < int(row))
            Check(E_FAIL, "readback pitch");
        if (streaming)
            StreamRows(section.view, from.pBits, row, h, UINT(from.Pitch));
        else
            dx9wire::CopyPackedRows(section.view, from.pBits, row, h, from.Pitch);
        const auto d = Now();
        VERIFY_CALL(staging->UnlockRect());
        Verify(section.view, row, pixels.data(), row, h, i);
        if (streaming)
            stream.Add(sample, c, d, tickUs);
        else
        {
            read.Add(sample, a, b, tickUs);
            lock.Add(sample, b, c, tickUs);
            copy.Add(sample, c, d, tickUs);
        }
#endif
    }
#ifdef _WIN64
    submit.Print("submit", w, h);
#else
    if (direct)
    {
        std::printf("RESULT DX9Transfer216 %s %ux%u direct accepted: pointer, pitch and bytes verified every frame "
                    "(%u warmup + %u measured)\n",
                    direct, w, h, Warm, Rounds);
        read.Print(direct, w, h);
        return;
    }
    read.Print("read", w, h);
    lock.Print("lock", w, h);
    copy.Print("copy", w, h);
    if (compare)
    {
        stream.Print("copy-SSE2-stream", w, h);
        std::printf("PASS DX9Transfer216 %ux%u AB/BA bytes verified every frame (%u warmup + %u measured per arm, "
                    "CPU copy only, no speed threshold)\n",
                    w, h, Warm, Rounds);
        return;
    }
#endif
    std::printf("PASS DX9Transfer216 %ux%u bytes verified every frame (%u warmup + %u measured)\n", w, h, Warm, Rounds);
}
} // namespace

int main()
{
    LARGE_INTEGER freq {};
    if (!QueryPerformanceFrequency(&freq) || freq.QuadPart <= 0)
        Check(E_FAIL, "QPC frequency");
    const double tickUs = 1000000. / double(freq.QuadPart);
#ifdef _WIN64
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    VERIFY_CALL(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0,
                                  D3D11_SDK_VERSION, &device, nullptr, &ctx));
    ComPtr<IDXGIDevice> dxgi;
    ComPtr<IDXGIAdapter> adapter;
    DXGI_ADAPTER_DESC desc {};
    VERIFY_CALL(device.As(&dxgi));
    VERIFY_CALL(dxgi->GetAdapter(&adapter));
    VERIFY_CALL(adapter->GetDesc(&desc));
    std::printf("DX9Transfer216 x64 D3D11 WARP adapter=%ls (synthetic CPU submission)\n", desc.Description);
    Run(device.Get(), ctx.Get(), 2560, 1440, tickUs);
    Run(device.Get(), ctx.Get(), 3840, 2160, tickUs);
#else
    const auto window = CreateWindowExW(0, L"STATIC", L"DX9Transfer216", WS_OVERLAPPEDWINDOW, 0, 0, 640, 360, nullptr,
                                        nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!window)
        Check(E_FAIL, "create window");
    ComPtr<IDirect3D9> api;
    api.Attach(Direct3DCreate9(D3D_SDK_VERSION));
    if (!api)
        Check(E_FAIL, "Direct3DCreate9");
    D3DADAPTER_IDENTIFIER9 id {};
    VERIFY_CALL(api->GetAdapterIdentifier(D3DADAPTER_DEFAULT, 0, &id));
    std::printf("DX9Transfer216 x86 plain D3D9 adapter=%s (synthetic CPU wall times)\n", id.Description);
    D3DPRESENT_PARAMETERS pp {};
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.BackBufferFormat = D3DFMT_A8R8G8B8;
    pp.BackBufferWidth = 640;
    pp.BackBufferHeight = 360;
    pp.hDeviceWindow = window;
    auto exParams = pp;
    ComPtr<IDirect3DDevice9> device;
    VERIFY_CALL(api->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, window, D3DCREATE_SOFTWARE_VERTEXPROCESSING, &pp,
                                  &device));
    Run(device.Get(), 2560, 1440, tickUs);
    Run(device.Get(), 3840, 2160, tickUs);
    Run(device.Get(), 2560, 1440, tickUs, "D3D9-direct");
    Run(device.Get(), 3840, 2160, tickUs, "D3D9-direct");
    device.Reset();
    api.Reset();
    ComPtr<IDirect3D9Ex> ex;
    ComPtr<IDirect3DDevice9Ex> exDevice;
    HRESULT result = Direct3DCreate9Ex(D3D_SDK_VERSION, &ex);
    if (SUCCEEDED(result))
        result = ex->CreateDeviceEx(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, window, D3DCREATE_SOFTWARE_VERTEXPROCESSING,
                                    &exParams, nullptr, &exDevice);
    if (FAILED(result))
        std::printf("RESULT DX9Transfer216 D3D9Ex device unavailable hr=0x%08lx (no timing)\n",
                    static_cast<unsigned long>(result));
    else
    {
        // Reference only. The product already prefers GPU sharing on Ex.
        Run(exDevice.Get(), 2560, 1440, tickUs, "D3D9Ex-direct");
        Run(exDevice.Get(), 3840, 2160, tickUs, "D3D9Ex-direct");
        exDevice.Reset();
    }
    DestroyWindow(window);
#endif
    return 0;
}
