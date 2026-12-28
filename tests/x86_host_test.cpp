// The 64-bit host of the 32-bit bridge on a stage in memory: a game that changes its back buffer's format at the same
// size. On the software adapter (WARP), on a desktop of its own.
// tools\test-x86-bridge.cmd runs it.
#define wmain HostMain
#include "../tools/dx9-x86/host.cpp"
#undef wmain

int main()
{
    SetThreadDesktop(CreateDesktopW(L"OptiScalerX86HostTest", nullptr, nullptr, 0, GENERIC_ALL, nullptr));
    Host& host = *new Host;
    host.window =
        CreateWindowW(L"STATIC", L"", WS_POPUP | WS_VISIBLE, 0, 0, 320, 200, nullptr, nullptr, nullptr, nullptr);
    const HWND child =
        CreateWindowW(L"STATIC", L"", WS_CHILD | WS_VISIBLE, 0, 0, 320, 200, host.window, nullptr, nullptr, nullptr);
    ComPtr<IDXGIDevice> dxgi;
    ComPtr<IDXGIAdapter> adapter;
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, nullptr, 0,
                                 D3D11_SDK_VERSION, &host.device, nullptr, &host.context)) ||
        FAILED(host.device.As(&dxgi)) || FAILED(dxgi->GetAdapter(&adapter)) ||
        FAILED(adapter->GetParent(IID_PPV_ARGS(&host.factory))))
        return 2;
    int failures = 0;
    uint64_t generation = 0;
    const std::pair<DXGI_FORMAT, const char*> formats[] { { DXGI_FORMAT_R8G8B8A8_UNORM, "RGBA8" },
                                                          { DXGI_FORMAT_B8G8R8A8_UNORM, "BGRA8" },
                                                          { DXGI_FORMAT_R10G10B10A2_UNORM, "RGB10A2" },
                                                          { DXGI_FORMAT_R8G8B8A8_UNORM, "RGBA8 again" } };
    for (const auto& [format, name] : formats)
    {
        dx9wire::Build request;
        request.generation = ++generation;
        request.window = static_cast<uint32_t>(reinterpret_cast<uintptr_t>(child));
        request.width = 320;
        request.height = 200;
        request.format = format;
        request.pitch = 320 * 4;
        request.transport = Transport::SharedMemory;
        request.handle = reinterpret_cast<uintptr_t>(
            CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, 320 * 200 * 4, nullptr));
        const Result result = host.Build(request);
        DXGI_SWAP_CHAIN_DESC1 desc {};
        if (host.swap)
            host.swap->GetDesc1(&desc);
        const bool ok = result == Result::Ready && desc.Format == format;
        std::printf("%s a %s back buffer: the host's swap chain is format %u\n", ok ? "PASS" : "FAIL", name,
                    unsigned(desc.Format));
        failures += !ok;
    }
    // Retain the actual WARP swap chain. An outstanding RTV binding must be removed
    // by the dedicated DX9 host before ResizeBuffers. Equal sizes need one history reset.
    static unsigned histories = 0;
    host.resetHistory = [] { ++histories; };
    host.dx9Game = GetCurrentProcessId();
    const std::pair<UINT, UINT> sizes[] {
        { 1024, 768 }, { 1920, 1080 }, { 2560, 1440 }, { 2560, 1440 }, { 1024, 768 }
    };
    auto* chain = host.swap.Get();
    for (unsigned i = 0; i < 5 * ARRAYSIZE(sizes); ++i)
    {
        const auto [w, h] = sizes[i % ARRAYSIZE(sizes)];
        DXGI_SWAP_CHAIN_DESC1 old {};
        if (!host.swap || FAILED(host.swap->GetDesc1(&old)))
            return 3;
        {
            ComPtr<ID3D11Texture2D> back;
            ComPtr<ID3D11RenderTargetView> rtv;
            if (FAILED(host.swap->GetBuffer(0, IID_PPV_ARGS(&back))) ||
                FAILED(host.device->CreateRenderTargetView(back.Get(), nullptr, &rtv)))
                return 4;
            host.context->OMSetRenderTargets(1, rtv.GetAddressOf(), nullptr);
        }
        host.Release();
        dx9wire::Build request;
        request.generation = ++generation;
        request.window = static_cast<uint32_t>(reinterpret_cast<uintptr_t>(child));
        request.width = w;
        request.height = h;
        request.format = DXGI_FORMAT_B8G8R8A8_UNORM;
        request.pitch = w * 4;
        request.transport = Transport::SharedMemory;
        const auto name = L"Local\\LemmyDX9Test-" + std::to_wstring(host.dx9Game) + L"-" + std::to_wstring(i);
        HANDLE mapping = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, w * h * 4, name.c_str());
        request.handle = reinterpret_cast<uintptr_t>(mapping);
        const auto before = histories;
        const bool same = old.Width == w && old.Height == h && old.Format == request.format;
        DXGI_SWAP_CHAIN_DESC1 now {};
        if (!mapping || host.Build(request) != Result::Ready || host.swap.Get() != chain ||
            FAILED(host.swap->GetDesc1(&now)) || now.Width != w || now.Height != h || now.Format != request.format ||
            histories != before + unsigned(same))
            return 5;
        host.Release();
        Handle leaked(OpenFileMappingW(FILE_MAP_READ, FALSE, name.c_str()));
        if (host.built || host.view || host.section || leaked)
            return 6;
    }
    std::printf("PASS WARP DX9: 25 generation changes, %u same-size invalidations, no mapping retained\n", histories);
    return failures;
}
