// Lemmylevni 2.1.14, candidate A: a feasibility probe, NOT product code. tools/dx9-x86/proxy.cpp is locked
// (tests/lemmylevni2/fg-korunan.txt), so nothing here changes the bridge. On a plain D3D9 device (World at War's case)
// the bridge reads the frame back with GetRenderTargetData into a system-memory surface, locks it and copies the rows
// into the shared section. This asks the runtime whether a D3DPOOL_SYSTEMMEM texture can wrap the section's memory
// (CreateTexture with a user-memory pointer in pSharedHandle) so that GetRenderTargetData writes the section directly,
// on a plain and on an Ex device, checks the bytes against the current path, and times both. Exit code 0 always:
// the lines starting with RESULT are the finding; a device the machine cannot create is reported as unknown.
#include <windows.h>
#include <d3d9.h>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#pragma comment(lib, "d3d9.lib")
#pragma comment(lib, "user32.lib")

namespace
{
constexpr UINT W = 2560, H = 1440;
HWND MakeWindow()
{
    WNDCLASSW wc {};
    wc.lpfnWndProc = DefWindowProcW;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = L"LemmyDx9Sysmem214";
    RegisterClassW(&wc);
    return CreateWindowW(wc.lpszClassName, L"probe", WS_OVERLAPPEDWINDOW, 0, 0, 640, 360, nullptr, nullptr,
                         wc.hInstance, nullptr);
}
struct Section
{
    HANDLE mapping = nullptr;
    void* view = nullptr;
    explicit Section(size_t bytes)
    {
        mapping = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, DWORD(bytes), nullptr);
        view = mapping ? MapViewOfFile(mapping, FILE_MAP_WRITE, 0, 0, bytes) : nullptr;
    }
    ~Section()
    {
        if (view)
            UnmapViewOfFile(view);
        if (mapping)
            CloseHandle(mapping);
    }
};
// The bridge's CopyPackedRows (tools/dx9-x86/GpuCopy213.h), restated: one memcpy when the pitch is the row.
void CopyPackedRows(void* dest, const void* src, UINT row, UINT height, INT pitch)
{
    if (pitch > 0 && UINT(pitch) == row)
    {
        std::memcpy(dest, src, size_t(height) * row);
        return;
    }
    for (UINT y = 0; y < height; ++y)
        std::memcpy(static_cast<BYTE*>(dest) + size_t(y) * row, static_cast<const BYTE*>(src) + ptrdiff_t(y) * pitch,
                    row);
}

void Probe(const char* kind, IDirect3DDevice9* device)
{
    IDirect3DTexture9* rt = nullptr;
    IDirect3DSurface9* rts = nullptr;
    if (FAILED(device->CreateTexture(W, H, 1, D3DUSAGE_RENDERTARGET, D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, &rt, nullptr)) ||
        FAILED(rt->GetSurfaceLevel(0, &rts)))
    {
        std::printf("RESULT %s: unknown (no render target)\n", kind);
        return;
    }
    // A pattern in the render target, uploaded through a system-memory surface (UpdateSurface).
    IDirect3DSurface9* upload = nullptr;
    device->CreateOffscreenPlainSurface(W, H, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &upload, nullptr);
    D3DLOCKED_RECT lr {};
    if (upload && SUCCEEDED(upload->LockRect(&lr, nullptr, 0)))
    {
        for (UINT y = 0; y < H; ++y)
            for (UINT x = 0; x < W; ++x)
                reinterpret_cast<uint32_t*>(static_cast<BYTE*>(lr.pBits) + size_t(y) * lr.Pitch)[x] =
                    (x * 2654435761u) ^ (y * 40503u) ^ 0xff000000u;
        upload->UnlockRect();
    }
    const HRESULT filled = upload ? device->UpdateSurface(upload, nullptr, rts, nullptr) : E_FAIL;
    // 2.1.13 path: readback surface, lock, copy into the section.
    const size_t bytes = size_t(W) * H * 4;
    Section current(bytes), direct(bytes);
    IDirect3DSurface9* readback = nullptr;
    const HRESULT made =
        device->CreateOffscreenPlainSurface(W, H, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &readback, nullptr);
    auto copyPath = [&]
    {
        D3DLOCKED_RECT from {};
        if (FAILED(device->GetRenderTargetData(rts, readback)) ||
            FAILED(readback->LockRect(&from, nullptr, D3DLOCK_READONLY)))
            return false;
        CopyPackedRows(current.view, from.pBits, W * 4, H, from.Pitch);
        readback->UnlockRect();
        return true;
    };
    const bool copied = SUCCEEDED(made) && copyPath();
    // Candidate: a system-memory texture over the section's own memory.
    IDirect3DTexture9* wrapped = nullptr;
    IDirect3DSurface9* wrappedSurface = nullptr;
    HANDLE pointer = reinterpret_cast<HANDLE>(direct.view);
    const HRESULT create =
        device->CreateTexture(W, H, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &wrapped, &pointer);
    HRESULT read = E_FAIL;
    bool same = false;
    double copyMs = 0, directMs = 0;
    if (SUCCEEDED(create) && SUCCEEDED(wrapped->GetSurfaceLevel(0, &wrappedSurface)))
    {
        std::memset(direct.view, 0x5a, bytes);
        read = device->GetRenderTargetData(rts, wrappedSurface);
        same = SUCCEEDED(read) && copied && std::memcmp(current.view, direct.view, bytes) == 0;
        // Does the texture really alias the section, or did the runtime copy the pointer's contents once?
        D3DLOCKED_RECT l {};
        bool aliases = false;
        if (SUCCEEDED(wrappedSurface->LockRect(&l, nullptr, D3DLOCK_READONLY)))
        {
            aliases = l.pBits == direct.view && UINT(l.Pitch) == W * 4;
            wrappedSurface->UnlockRect();
        }
        using Clock = std::chrono::steady_clock;
        constexpr int rounds = 60;
        auto t0 = Clock::now();
        for (int i = 0; i < rounds; ++i)
            copyPath();
        auto t1 = Clock::now();
        for (int i = 0; i < rounds; ++i)
            device->GetRenderTargetData(rts, wrappedSurface);
        auto t2 = Clock::now();
        copyMs = std::chrono::duration<double, std::milli>(t1 - t0).count() / rounds;
        directMs = std::chrono::duration<double, std::milli>(t2 - t1).count() / rounds;
        std::printf("RESULT %s: user-memory system texture accepted (hr=0x%08lx), GetRenderTargetData hr=0x%08lx, "
                    "aliases the section=%d, bytes equal to the 2.1.13 path=%d (fill hr=0x%08lx)\n",
                    kind, (unsigned long) create, (unsigned long) read, aliases, same, (unsigned long) filled);
        std::printf("RESULT %s: %ux%u readback+lock+copy %.3f ms, direct readback %.3f ms (CPU wall time on this "
                    "machine's D3D9 device, %d rounds)\n",
                    kind, W, H, copyMs, directMs, rounds);
    }
    else
        std::printf("RESULT %s: user-memory system texture refused (CreateTexture hr=0x%08lx); the 2.1.13 path "
                    "%s\n",
                    kind, (unsigned long) create, copied ? "works" : "also failed here");
    if (wrappedSurface)
        wrappedSurface->Release();
    if (wrapped)
        wrapped->Release();
    if (readback)
        readback->Release();
    if (upload)
        upload->Release();
    rts->Release();
    rt->Release();
}
} // namespace

int main()
{
    HWND window = MakeWindow();
    D3DPRESENT_PARAMETERS pp {};
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.BackBufferFormat = D3DFMT_A8R8G8B8;
    pp.BackBufferWidth = 640;
    pp.BackBufferHeight = 360;
    pp.hDeviceWindow = window;
    if (IDirect3D9* d3d = Direct3DCreate9(D3D_SDK_VERSION))
    {
        IDirect3DDevice9* device = nullptr;
        const HRESULT hr = d3d->CreateDevice(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, window,
                                             D3DCREATE_SOFTWARE_VERTEXPROCESSING, &pp, &device);
        if (SUCCEEDED(hr))
        {
            D3DADAPTER_IDENTIFIER9 id {};
            d3d->GetAdapterIdentifier(D3DADAPTER_DEFAULT, 0, &id);
            std::printf("adapter: %s\n", id.Description);
            Probe("plain D3D9 (World at War's device)", device);
            device->Release();
        }
        else
            std::printf("RESULT plain D3D9: unknown (no device on this machine, hr=0x%08lx)\n", (unsigned long) hr);
        d3d->Release();
    }
    IDirect3D9Ex* ex = nullptr;
    if (SUCCEEDED(Direct3DCreate9Ex(D3D_SDK_VERSION, &ex)))
    {
        IDirect3DDevice9Ex* device = nullptr;
        const HRESULT hr = ex->CreateDeviceEx(D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, window,
                                              D3DCREATE_SOFTWARE_VERTEXPROCESSING, &pp, nullptr, &device);
        if (SUCCEEDED(hr))
        {
            Probe("D3D9Ex (the bridge shares a GPU texture there; reference only)", device);
            device->Release();
        }
        else
            std::printf("RESULT D3D9Ex: unknown (no device, hr=0x%08lx)\n", (unsigned long) hr);
        ex->Release();
    }
    DestroyWindow(window);
    return 0;
}
