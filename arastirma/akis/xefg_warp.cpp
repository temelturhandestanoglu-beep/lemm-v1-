// Does the pinned, unmodified XeFG runtime accept D3D12 WARP? No hooks or hardware overrides.
#include <windows.h>
#include <wrl/client.h>
#include <xefg_swapchain_d3d12.h>
#include <cstdio>
#include <xell_d3d12.h>

static void logMessage(const char* message, xefg_swapchain_logging_level_t, void*)
{
    std::printf("XeFG SDK: %s\n", message);
}

using Microsoft::WRL::ComPtr;

int main()
{
    setvbuf(stdout, nullptr, _IONBF, 0);
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> device;
    if (FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) ||
        FAILED(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter))) ||
        FAILED(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device))))
        return 2;
    DXGI_ADAPTER_DESC1 desc {};
    if (FAILED(adapter->GetDesc1(&desc)) || !(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE))
        return 3;
    xefg_swapchain_version_t version {};
    if (xefgSwapChainGetVersion(&version) != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        return 4;
    std::printf("WARP adapter=%04x:%04x XeFG version=%u.%u.%u\n", desc.VendorId, desc.DeviceId,
                unsigned(version.major), unsigned(version.minor), unsigned(version.patch));
    std::fflush(stdout);
    xefg_swapchain_handle_t ctx = nullptr;
    const auto create = xefgSwapChainD3D12CreateContext(device.Get(), &ctx);
    std::printf("XeFG CreateContext=%d handle=%d\n", int(create), ctx != nullptr);
    if (create == XEFG_SWAPCHAIN_RESULT_ERROR_UNSUPPORTED_DEVICE ||
        create == XEFG_SWAPCHAIN_RESULT_ERROR_UNSUPPORTED_DRIVER)
    {
        std::puts("XeFG rejected WARP before any swap chain or interpolation");
        return 0;
    }
    if (create < 0 || !ctx)
        return 5;
    xefgSwapChainSetLoggingCallback(ctx, XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG, logMessage, nullptr);
    xell_context_handle_t latency = nullptr;
    auto latencyResult = xellD3D12CreateContext(device.Get(), &latency);
    std::printf("XeLL CreateContext=%d handle=%d\n", int(latencyResult), latency != nullptr);
    if (latency)
        std::printf("XeFG attach XeLL=%d\n", int(xefgSwapChainSetLatencyReduction(ctx, latency)));
    xefg_swapchain_properties_t properties {};
    auto result = xefgSwapChainGetProperties(ctx, &properties);
    std::printf("XeFG GetProperties=%d maxInterpolated=%u\n", int(result), properties.maxSupportedInterpolations);
    xefg_swapchain_d3d12_init_params_t params {};
    params.maxInterpolatedFrames = 1;
    params.initFlags = XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV;
    result = xefgSwapChainD3D12GetProperties(ctx, &params, 2560, 1440, DXGI_FORMAT_R8G8B8A8_UNORM, &properties);
    std::printf("XeFG D3D12GetProperties 1440p=%d\n", int(result));
    std::fflush(stdout);
    result = xefgSwapChainD3D12BuildPipelines(ctx, nullptr, 1, params.initFlags);
    std::printf("XeFG BuildPipelines=%d (no generated frames in this probe)\n", int(result));
    ComPtr<ID3D12CommandQueue> queue;
    D3D12_COMMAND_QUEUE_DESC queueDesc {};
    if (FAILED(device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&queue))))
        return 7;
    HWND window = CreateWindowExW(0, L"STATIC", L"XeFG lab", WS_OVERLAPPEDWINDOW, 0, 0, 640, 360,
                                  nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!window)
        return 8;
    DXGI_SWAP_CHAIN_DESC1 desc1 {};
    desc1.Width = 640;
    desc1.Height = 360;
    desc1.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    desc1.SampleDesc.Count = 1;
    desc1.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc1.BufferCount = 3;
    desc1.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    ComPtr<IDXGISwapChain1> raw;
    auto hr = factory->CreateSwapChainForHwnd(queue.Get(), window, &desc1, nullptr, nullptr, &raw);
    std::printf("DXGI raw swapchain=0x%08lx\n", (unsigned long) hr);
    if (FAILED(hr))
        return 9;
    params.pApplicationSwapChain = raw.Get();
    result = xefgSwapChainD3D12InitFromSwapChain(ctx, queue.Get(), &params);
    std::printf("XeFG InitFromSwapChain=%d\n", int(result));
    raw.Reset();
    if (result >= 0)
    {
        ComPtr<IDXGISwapChain3> proxy;
        result = xefgSwapChainD3D12GetSwapChainPtr(ctx, IID_PPV_ARGS(&proxy));
        std::printf("XeFG proxy=%d handle=%d\n", int(result), proxy != nullptr);
        if (proxy)
        {
            auto enabled = xefgSwapChainSetEnabled(ctx, 1);
            std::printf("XeFG enabled=%d\n", int(enabled));
        }
    }
    const auto destroyed = xefgSwapChainDestroy(ctx);
    if (latency)
        xellDestroyContext(latency);
    DestroyWindow(window);
    return destroyed < 0 ? 6 : 0;
}
