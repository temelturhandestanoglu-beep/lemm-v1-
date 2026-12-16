// Compile the former runtime inputs independently, then ask WARP to accept the shipped DXBC.
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstdio>
#include <cstring>
#include "../OptiScaler/dlssnr/amd/PresentShaders212.h"
#include "LemmyGuardDxbc.h"
using Microsoft::WRL::ComPtr;

int main()
{
    ComPtr<ID3D11Device> device;
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, nullptr, 0, D3D11_SDK_VERSION, &device,
                                 nullptr, nullptr)))
        return 1;
    auto check = [&](const char* name, const char* profile, const char* src, size_t len, const BYTE* data, SIZE_T n)
    {
        ComPtr<ID3DBlob> bytecode;
        if (FAILED(D3DCompile(src, len, name, nullptr, nullptr, "main", profile, 0, 0, &bytecode, nullptr)) ||
            bytecode->GetBufferSize() != n || std::memcmp(bytecode->GetBufferPointer(), data, n))
            return false;
        ComPtr<ID3D11VertexShader> vs;
        ComPtr<ID3D11PixelShader> ps;
        ComPtr<ID3D11ComputeShader> cs;
        HRESULT hr = profile[0] == 'v'   ? device->CreateVertexShader(data, n, nullptr, &vs)
                     : profile[0] == 'p' ? device->CreatePixelShader(data, n, nullptr, &ps)
                                         : device->CreateComputeShader(data, n, nullptr, &cs);
        if (SUCCEEDED(hr))
            std::printf("PASS embedded %s matches runtime and WARP creation\n", name);
        return SUCCEEDED(hr);
    };
#define MATCH(id, name, target, skip)                                                                                  \
    check(name, target, LemmyPresentSource::id, sizeof(LemmyPresentSource::id) - skip, LemmyGuardDxbc::id,             \
          sizeof(LemmyGuardDxbc::id))
    return MATCH(PresentCompose, "Final-image compose", "cs_5_0", 1) &&
                   MATCH(PresentDensify, "Optical Flow densify", "cs_5_0", 1) &&
                   MATCH(PresentVS, "Final-image VS", "vs_5_0", 1) && MATCH(PresentPS, "Final-image PS", "ps_5_0", 1) &&
                   MATCH(PresentVS, "Depth capture VS", "vs_5_0", 0) &&
                   MATCH(PresentDepth, "Depth capture PS", "ps_5_0", 0)
               ? 0
               : 2;
}
