// GPL-3.0. Read-only sparse grid of engine motion and pre-NR brightness.
// Reuses the existing NR list and completion fence. No queue operations or CPU waits.
#pragma once
#include "GameTrial.h"
#include <d3d12.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
namespace Game213
{
class Probe
{
    using U = unsigned;
    template <class T> using Ptr = Microsoft::WRL::ComPtr<T>;
    Ptr<ID3D12RootSignature> root;
    Ptr<ID3D12PipelineState> pipe;
    Ptr<ID3D12DescriptorHeap> heap;
    Ptr<ID3D12Resource> grid, read;
    static constexpr U count = 32 * 18, bytes = count * 12;
    std::array<float, count> previous {};
    bool paired = false, failed = false;
    float scale = 1;
    UINT64 fenceValue = 0;

    bool Init(ID3D12Device* d)
    {
        D3D12_DESCRIPTOR_RANGE range { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 2, 0, 0, 0 };
        D3D12_ROOT_PARAMETER p[2] {};
        p[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        p[0].DescriptorTable = { 1, &range };
        p[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        D3D12_ROOT_SIGNATURE_DESC desc { 2, p };
        Ptr<ID3DBlob> blob;
        if (FAILED(D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &blob, nullptr)) ||
            FAILED(d->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root))))
            return false;
        blob.Reset();
        static constexpr char code[] = R"(
Texture2D<float4> colour:register(t0);
Texture2D<float2> motion:register(t1);
RWStructuredBuffer<float3> grid:register(u0);
[numthreads(8,6,1)] void sampleGrid(uint3 t:SV_DispatchThreadID){
    uint w,h;
    colour.GetDimensions(w,h);
    int2 p=(t.xy*2+1)*uint2(w,h)/uint2(64,36);
    grid[t.x+32*t.y]=float3(motion.Load(int3(p,0)),dot(colour.Load(int3(p,0)).rgb,float3(54,183,19)));
})";
        if (FAILED(D3DCompile(code, sizeof(code) - 1, nullptr, nullptr, nullptr, "sampleGrid", "cs_5_0", 0, 0, &blob,
                              nullptr)))
            return false;
        D3D12_COMPUTE_PIPELINE_STATE_DESC cs {};
        cs.pRootSignature = root.Get();
        cs.CS = { blob->GetBufferPointer(), blob->GetBufferSize() };
        D3D12_DESCRIPTOR_HEAP_DESC hp { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, 2,
                                        D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE };
        if (FAILED(d->CreateComputePipelineState(&cs, IID_PPV_ARGS(&pipe))) ||
            FAILED(d->CreateDescriptorHeap(&hp, IID_PPV_ARGS(&heap))))
            return false;
        D3D12_RESOURCE_DESC r {};
        r.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        r.Width = bytes;
        r.DepthOrArraySize = r.MipLevels = r.Height = r.SampleDesc.Count = 1;
        r.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        D3D12_HEAP_PROPERTIES mem {};
        mem.Type = D3D12_HEAP_TYPE_READBACK;
        if (FAILED(d->CreateCommittedResource(&mem, D3D12_HEAP_FLAG_NONE, &r, D3D12_RESOURCE_STATE_COPY_DEST, nullptr,
                                              IID_PPV_ARGS(&read))))
            return false;
        mem.Type = D3D12_HEAP_TYPE_DEFAULT;
        r.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        return SUCCEEDED(d->CreateCommittedResource(
            &mem, D3D12_HEAP_FLAG_NONE, &r, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, nullptr, IID_PPV_ARGS(&grid)));
    }

  public:
    bool Record(ID3D12Device* d, ID3D12GraphicsCommandList* list, ID3D12Resource* input, ID3D12Resource* raw,
                UINT64 next, bool cut)
    {
        if (cut)
            paired = false;
        if (failed || (!grid && !Init(d)))
        {
            failed = true;
            return false;
        }
        scale = 1440.f / float(input->GetDesc().Height);
        auto h = heap->GetCPUDescriptorHandleForHeapStart();
        d->CreateShaderResourceView(input, nullptr, h);
        h.ptr += d->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        d->CreateShaderResourceView(raw, nullptr, h);
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root.Get());
        list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        list->SetComputeRootUnorderedAccessView(1, grid->GetGPUVirtualAddress());
        list->SetPipelineState(pipe.Get());
        list->Dispatch(4, 3, 1);
        D3D12_RESOURCE_BARRIER b {};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = { grid.Get(), 0, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE };
        list->ResourceBarrier(1, &b);
        list->CopyBufferRegion(read.Get(), 0, grid.Get(), 0, bytes);
        std::swap(b.Transition.StateBefore, b.Transition.StateAfter);
        list->ResourceBarrier(1, &b);
        fenceValue = next;
        return true;
    }
    Motion Collect(ID3D12Fence* f)
    {
        if (!fenceValue || !f || f->GetCompletedValue() < fenceValue || f->GetCompletedValue() == UINT64_MAX)
            return {};
        fenceValue = 0;
        void* ptr = nullptr;
        D3D12_RANGE area { 0, bytes }, none {};
        if (FAILED(read->Map(0, &area, &ptr)))
            return {};
        const auto v = static_cast<const float*>(ptr);
        std::array<float, count> x, y;
        U n = 0, changes = 0, regions = 0;
        for (U i = 0; i < count; ++i)
        {
            float lum = v[i * 3 + 2];
            if (std::abs(previous[i] - lum) >= 3)
            {
                ++changes;
                regions |= 1u << ((i / 192) * 4 + (i % 32) / 8);
            }
            previous[i] = lum;
            if (std::isfinite(v[i * 3]) && std::isfinite(v[i * 3 + 1]))
            {
                x[n] = v[i * 3] * scale;
                y[n++] = v[i * 3 + 1] * scale;
            }
        }
        read->Unmap(0, &none);
        const bool usable = paired && n >= count * 3 / 4;
        paired = true;
        if (!usable)
            return {};
        std::nth_element(x.begin(), x.begin() + n / 2, x.begin() + n);
        std::nth_element(y.begin(), y.begin() + n / 2, y.begin() + n);
        return { true, changes >= 6 && (regions & (regions - 1)) != 0, x[n / 2], y[n / 2] };
    }
};
} // namespace Game213
