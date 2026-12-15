// M. Independent WARP workload; no registration, supplied identity or cache selection.
// Stats only. Runs from A/lab.exe and B/lab.exe. Both consume the same shader directory.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <initguid.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <array>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string_view>
#include "states.h"
#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
static_assert(sizeof(void*) == 8 && D3D12_SDK_VERSION == 621);
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

using Microsoft::WRL::ComPtr;
static void require_ok(const char* api, HRESULT hr) {
    if (hr != S_OK) {
        std::printf("M ERROR api=%s hr=0x%08lX\n",api,static_cast<unsigned long>(hr));
        throw std::runtime_error(api);
    }
}

int main(int argc, char** argv) try {
    const bool empty = argc==2 && std::string_view(argv[1])=="empty";
    if (argc!=1 && !empty) return 2;
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    DXGI_ADAPTER_DESC1 d{};
    require_ok("factory",CreateDXGIFactory2(0,IID_PPV_ARGS(&factory)));
    require_ok("warp",factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)));
    require_ok("adapter",adapter->GetDesc1(&d));
    if (!(d.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)) return 3;
    ComPtr<ID3D12Device> dev;
    require_ok("device",D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&dev)));
    ComPtr<ID3D12DeviceStatistics> stats;
    require_ok("statistics",dev.As(&stats));
    auto sample=[&](const char* stage) {
        D3D12_STATE_OBJECT_STATISTICS s{};
        require_ok("sample",stats->GetStateObjectStatistics(&s));
        const auto& p=s.PipelineStateObjectStatistics;
        std::printf("M SNAP %s default=%u created=%u psdb_miss=%u total_miss=%u unknown=%u\n",
            stage,unsigned(s.DefaultPSDBRegistered!=FALSE),p.NumCreated,p.NumPSDBCacheMissed,
            p.NumTotalCacheMissed,p.NumCacheUnknown);
    };
    D3D12_FEATURE_DATA_SHADERCACHE_ABI_SUPPORT abi{};
    auto hr=dev->CheckFeatureSupport(D3D12_FEATURE_SHADER_CACHE_ABI_SUPPORT,&abi,sizeof(abi));
    abi.szAdapterFamily[127]=0;
    std::printf("M WARP pci=%04X:%04X abi_hr=0x%08lX family=%ls min=%llu max=%llu\n",
        d.VendorId,d.DeviceId,static_cast<unsigned long>(hr),abi.szAdapterFamily,
        abi.MinimumABISupportVersion,abi.MaximumABISupportVersion);
    sample("before");
    auto owners=std::make_unique<Case[]>(128);
    std::array<ComPtr<ID3D12PipelineState>,128> objects;
    if (!empty) for (unsigned i=0;i<128;++i) {
        make_state(owners[i],int(i/16),i%16,dev.Get());
        require_ok("graphics",dev->CreateGraphicsPipelineState(&owners[i].g,IID_PPV_ARGS(&objects[i])));
        if (!objects[i]) return 4;
    }
    sample("after");
    Sleep(15);
    sample("later");
    return 0;
} catch (const std::exception& e) {
    std::printf("M ERROR exception=%s\n",e.what());
    return 5;
}
