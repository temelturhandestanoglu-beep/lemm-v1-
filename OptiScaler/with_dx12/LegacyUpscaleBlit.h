#pragma once
// Lemmylevni 1.4.7: the swapchain side of FSR upscaling for legacy games. The game's lower-resolution frame goes
// unscaled into the top-left of a full-size "canvas" (what FSR, F5 and the depth work on), and is drawn plainly
// stretched (bilinear, "uzamsal ölçekleme") into the D3D12 backbuffer, so a frame FSR does not take is still a whole
// picture. Nothing here is FSR.
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cstring>
#include <string>
#include <vector>

namespace LegacyUpscale
{
using Microsoft::WRL::ComPtr;

class Blit
{
  public:
    ID3D12Resource* Canvas() const { return canvas.Get(); }
    UINT RenderWidth() const { return renderWidth; }
    UINT RenderHeight() const { return renderHeight; }
    const std::string& Error() const { return error; }

    bool NrFirst() const { return nrFirst; }

    // w x h: the backbuffer. nrFirstLayout: the canvas has the game's size (NR works on it before the upscale) and is
    // render-target capable, resting in COMMON; otherwise it has the backbuffer's size, resting in COPY_SOURCE.
    bool Ensure(ID3D12Device* d, UINT w, UINT h, DXGI_FORMAT f, UINT rw, UINT rh, bool nrFirstLayout)
    {
        const UINT cw = nrFirstLayout ? rw : w, ch = nrFirstLayout ? rh : h;
        renderWidth = rw;
        renderHeight = rh;
        if (canvas && pipeline && srvHeap && rtvHeap && d == device.Get() && w == width && h == height && f == format &&
            cw == canvasWidth && ch == canvasHeight && nrFirstLayout == nrFirst)
            return true;
        nrFirst = nrFirstLayout;
        canvasWidth = cw;
        canvasHeight = ch;
        rest = nrFirst ? D3D12_RESOURCE_STATE_COMMON : D3D12_RESOURCE_STATE_COPY_SOURCE;
        // A replaced canvas may still be read by a frame in flight: it is kept, a few at most.
        if (canvas) retired.push_back(canvas);
        if (retired.size() > 4) retired.erase(retired.begin());
        canvas.Reset();
        pipeline.Reset();
        device = d;
        width = w;
        height = h;
        format = f;
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC desc {};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = cw;
        desc.Height = ch;
        if (nrFirst) desc.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
        desc.DepthOrArraySize = 1;
        desc.MipLevels = 1;
        desc.SampleDesc.Count = 1;
        desc.Format = f;
        // Zero-initialised by D3D12: the area outside the game's image stays black.
        if (FAILED(d->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, rest,
                                              nullptr, IID_PPV_ARGS(&canvas))))
            return false;
        D3D12_DESCRIPTOR_RANGE range { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 1, &range };
        params[0].ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 4 };
        params[1].ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.MaxLOD = D3D12_FLOAT32_MAX;
        sampler.ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        rd.NumStaticSamplers = 1;
        rd.pStaticSamplers = &sampler;
        ComPtr<ID3DBlob> blob, errors, vertex, pixel;
        if (FAILED(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors)) ||
            FAILED(d->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root))))
            return false;
        const char* vs = "struct V{float4 p:SV_Position;float2 uv:TEXCOORD0;};"
                         "V main(uint id:SV_VertexID){V o;float2 t=float2((id<<1)&2,id&2);o.uv=t;"
                         "o.p=float4(t*float2(2,-2)+float2(-1,1),0,1);return o;}";
        // scale = render/canvas, limit = the last render texel centre in uv.
        const char* ps = "Texture2D<float4> src:register(t0);SamplerState s:register(s0);"
                         "cbuffer C:register(b0){float2 scale;float2 limit;};"
                         "float4 main(float4 p:SV_Position,float2 uv:TEXCOORD0):SV_Target{"
                         "return src.SampleLevel(s,min(uv*scale,limit),0);}";
        if (FAILED(D3DCompile(vs, std::strlen(vs), "upscale VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &vertex,
                              &errors)) ||
            FAILED(D3DCompile(ps, std::strlen(ps), "upscale PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &pixel,
                              &errors)))
        {
            error = errors ? std::string(static_cast<const char*>(errors->GetBufferPointer()), errors->GetBufferSize())
                           : std::string("shader compile failed");
            canvas.Reset();
            return false;
        }
        D3D12_GRAPHICS_PIPELINE_STATE_DESC pso {};
        pso.pRootSignature = root.Get();
        pso.VS = { vertex->GetBufferPointer(), vertex->GetBufferSize() };
        pso.PS = { pixel->GetBufferPointer(), pixel->GetBufferSize() };
        pso.BlendState.RenderTarget[0].RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
        pso.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
        pso.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
        pso.RasterizerState.DepthClipEnable = TRUE;
        pso.SampleMask = UINT_MAX;
        pso.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        pso.NumRenderTargets = 1;
        pso.RTVFormats[0] = f;
        pso.SampleDesc.Count = 1;
        if (FAILED(d->CreateGraphicsPipelineState(&pso, IID_PPV_ARGS(&pipeline))))
            return false;
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 1;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        if (FAILED(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&srvHeap))))
            return false;
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
        if (FAILED(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&rtvHeap))))
            return false;
        d->CreateShaderResourceView(canvas.Get(), nullptr, srvHeap->GetCPUDescriptorHandleForHeapStart());
        return true;
    }

    // source: the game's frame in COPY_SOURCE. back: the full-size backbuffer in COPY_DEST, left in COPY_DEST.
    void Record(ID3D12GraphicsCommandList* c, ID3D12Resource* source, ID3D12Resource* back)
    {
        Barrier(c, canvas.Get(), rest, D3D12_RESOURCE_STATE_COPY_DEST);
        D3D12_TEXTURE_COPY_LOCATION to {}, from {};
        to.pResource = canvas.Get();
        from.pResource = source;
        c->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(c, canvas.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
        Barrier(c, back, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_RENDER_TARGET);
        // The RTV is read when OMSetRenderTargets records, so one slot serves every backbuffer.
        const auto rtv = rtvHeap->GetCPUDescriptorHandleForHeapStart();
        device->CreateRenderTargetView(back, nullptr, rtv);
        ID3D12DescriptorHeap* heaps[] = { srvHeap.Get() };
        c->SetDescriptorHeaps(1, heaps);
        c->SetGraphicsRootSignature(root.Get());
        c->SetPipelineState(pipeline.Get());
        c->SetGraphicsRootDescriptorTable(0, srvHeap->GetGPUDescriptorHandleForHeapStart());
        const float w = float(width), h = float(height);
        const float cw = float(canvasWidth), ch = float(canvasHeight);
        const float constants[4] = { renderWidth / cw, renderHeight / ch, (renderWidth - 0.5f) / cw,
                                     (renderHeight - 0.5f) / ch };
        c->SetGraphicsRoot32BitConstants(1, 4, constants, 0);
        D3D12_VIEWPORT vp { 0.f, 0.f, w, h, 0.f, 1.f };
        D3D12_RECT rect { 0, 0, static_cast<LONG>(width), static_cast<LONG>(height) };
        c->RSSetViewports(1, &vp);
        c->RSSetScissorRects(1, &rect);
        c->OMSetRenderTargets(1, &rtv, FALSE, nullptr);
        c->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        c->DrawInstanced(3, 1, 0, 0);
        Barrier(c, back, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_DEST);
        Barrier(c, canvas.Get(), D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE, rest);
    }

  private:
    static void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a,
                        D3D12_RESOURCE_STATES b)
    {
        D3D12_RESOURCE_BARRIER v {};
        v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        v.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b };
        c->ResourceBarrier(1, &v);
    }
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12Resource> canvas;
    std::vector<ComPtr<ID3D12Resource>> retired;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12DescriptorHeap> srvHeap, rtvHeap;
    UINT width = 0, height = 0, renderWidth = 0, renderHeight = 0, canvasWidth = 0, canvasHeight = 0;
    bool nrFirst = false;
    D3D12_RESOURCE_STATES rest = D3D12_RESOURCE_STATE_COPY_SOURCE;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    std::string error;
};
} // namespace LegacyUpscale
