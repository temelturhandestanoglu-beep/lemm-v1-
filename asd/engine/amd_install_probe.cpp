// Read-only discovery for this lab's single target. Never use the default GPU.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstdio>
#include <string_view>

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
static_assert(sizeof(void*) == 8 && D3D12_SDK_VERSION == 621);
extern "C" {
    __declspec(dllexport) extern const UINT D3D12SDKVersion = D3D12_SDK_VERSION;
    __declspec(dllexport) extern const char* D3D12SDKPath = ".\\D3D12\\";
}

int main() {
    using Microsoft::WRL::ComPtr;
    ComPtr<IDXGIFactory4> factory;
    if (FAILED(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)))) return 0;
    ComPtr<IDXGIAdapter1> selected;
    DXGI_ADAPTER_DESC1 info{};
    for (UINT i = 0;; ++i) {
        ComPtr<IDXGIAdapter1> candidate;
        HRESULT hr = factory->EnumAdapters1(i, &candidate);
        if (hr == DXGI_ERROR_NOT_FOUND) break;
        DXGI_ADAPTER_DESC1 d{};
        if (FAILED(hr) || FAILED(candidate->GetDesc1(&d))) return 0;
        if ((d.Flags & (DXGI_ADAPTER_FLAG_SOFTWARE | DXGI_ADAPTER_FLAG_REMOTE)) ||
            d.VendorId != 0x1002 || d.DeviceId != 0x7550) continue;
        if (selected.Get()) return 0; // ambiguous, even if only one description matches
        selected = candidate;
        info = d;
    }
    if (!selected.Get()) return 0;
    const std::wstring_view name(info.Description);
    if (name != L"AMD Radeon RX 9070 XT" && name != L"AMD Radeon(TM) RX 9070 XT") return 0;
    LARGE_INTEGER v{};
    if (FAILED(selected->CheckInterfaceSupport(__uuidof(IDXGIDevice), &v))) return 0;
    ComPtr<ID3D12Device> device;
    if (FAILED(D3D12CreateDevice(selected.Get(), D3D_FEATURE_LEVEL_11_0,
                                  IID_PPV_ARGS(&device)))) return 0;
    D3D12_FEATURE_DATA_SHADERCACHE_ABI_SUPPORT abi{};
    if (FAILED(device->CheckFeatureSupport(D3D12_FEATURE_SHADER_CACHE_ABI_SUPPORT,
                                            &abi, sizeof(abi)))) return 0;
    abi.szAdapterFamily[127] = 0;
    if (std::wstring_view(abi.szAdapterFamily) != L"AMD_NAVI48:gfx1201") return 0;
    std::printf("%u|%u|%ls|%u.%u.%u.%u|%ls|%llu|%llu\n", info.VendorId, info.DeviceId,
                info.Description, unsigned(HIWORD(v.HighPart)), unsigned(LOWORD(v.HighPart)),
                unsigned(HIWORD(v.LowPart)), unsigned(LOWORD(v.LowPart)),
                abi.szAdapterFamily, abi.MinimumABISupportVersion, abi.MaximumABISupportVersion);
}
