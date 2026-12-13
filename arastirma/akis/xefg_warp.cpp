// Does the pinned, unmodified XeFG runtime accept D3D12 WARP? No hooks or hardware overrides.
#include <windows.h>
#include <wrl/client.h>
#include <xefg_swapchain_d3d12.h>
#include <cstdio>

using Microsoft::WRL::ComPtr;

int main()
{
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
    return xefgSwapChainDestroy(ctx) < 0 ? 6 : 0;
}
