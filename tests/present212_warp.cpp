// Compile the former runtime inputs independently, then ask WARP to accept the shipped DXBC.
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstdio>
#include <cstring>
#include "../OptiScaler/dlssnr/amd/PresentShaders212.h"
#include "../OptiScaler/dlssnr/amd/CaptureCopy11.h"
#include "LemmyGuardDxbc.h"
using Microsoft::WRL::ComPtr;

static bool CheckCopy(ID3D11Device* device)
{
    ComPtr<ID3D11DeviceContext> context;
    device->GetImmediateContext(&context);
    D3D11_QUERY_DESC query { D3D11_QUERY_OCCLUSION_PREDICATE, 0 };
    ComPtr<ID3D11Predicate> predicate;
    if (FAILED(device->CreatePredicate(&query, &predicate)))
        return false;
    context->Begin(predicate.Get());
    context->End(predicate.Get());
    D3D11_TEXTURE2D_DESC desc {};
    desc.Width = desc.Height = desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
    desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    desc.Usage = D3D11_USAGE_DEFAULT;
    ComPtr<ID3D11Texture2D> source;
    if (FAILED(device->CreateTexture2D(&desc, nullptr, &source)))
        return false;
    desc.Usage = D3D11_USAGE_STAGING;
    desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    ComPtr<ID3D11Texture2D> readback;
    if (FAILED(device->CreateTexture2D(&desc, nullptr, &readback)))
        return false;
    for (BOOL comparison = FALSE; comparison <= TRUE; ++comparison)
    {
        const UINT pixel = 0xff307080u + comparison;
        context->UpdateSubresource(source.Get(), 0, nullptr, &pixel, sizeof(pixel), 0);
        context->SetPredication(predicate.Get(), comparison);
        AmdPresentExperimental::CopyUnconditional11(context.Get(), readback.Get(), source.Get());
        ComPtr<ID3D11Predicate> restored;
        BOOL value = !comparison;
        context->GetPredication(&restored, &value);
        context->SetPredication(nullptr, FALSE);
        if (restored.Get() != predicate.Get() || value != comparison)
            return false;
        D3D11_MAPPED_SUBRESOURCE mapped {};
        if (FAILED(context->Map(readback.Get(), 0, D3D11_MAP_READ, 0, &mapped)))
            return false;
        const bool copied = std::memcmp(mapped.pData, &pixel, sizeof(pixel)) == 0;
        context->Unmap(readback.Get(), 0);
        if (!copied)
            return false;
    }
    std::puts("PASS WARP D3D11 exact copy under both predicate values and restoration");
    return true;
}

int main()
{
    ComPtr<ID3D11Device> device;
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, nullptr, 0, D3D11_SDK_VERSION, &device,
                                 nullptr, nullptr)))
        return 1;
    if (!CheckCopy(device.Get()))
        return 3;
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
