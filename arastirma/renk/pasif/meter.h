#pragma once
// Standalone lab adapter for the existing WARP fixture. Record after the guard, before composition.
// The host already owns the completion fence. Never wait here or issue a separate queue submission.
#include <array>
#include <cstdint>

struct Schedule
{
    bool enabled = false;
    UINT64 deadline = 0;
    bool pending = false;

    bool Due(UINT64 now, bool valid) const { return enabled && valid && !pending && now >= deadline; }
    void Recorded(UINT64 now)
    {
        pending = true;
        deadline = now + 180000;
    }
};

class SdrMeter
{
  public:
    static constexpr UINT stride = 268, bytes = 3 * stride * sizeof(UINT);
    using Sample = std::array<UINT, 3 * stride>;
    Schedule timer;

  private:
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    ComPtr<ID3D12DescriptorHeap> heap;
    ComPtr<ID3D12Resource> zeros, stats, readback;
    UINT seed = 0;
    void Create(Gpu& g, const wchar_t* shader)
    {
        auto d = g.device.Get();
        D3D12_DESCRIPTOR_RANGE range { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 3, 0, 0, 0 };
        D3D12_ROOT_PARAMETER p[3] {};
        p[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        p[0].DescriptorTable = { 1, &range };
        p[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_UAV;
        p[1].Descriptor = { 0, 0 };
        p[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        p[2].Constants = { 0, 0, 5 };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 3;
        rd.pParameters = p;
        ComPtr<ID3DBlob> b, err;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &err), "serialize meter");
        Check(d->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&root)), "meter root");
        b.Reset();
        HRESULT hr = D3DCompileFromFile(shader, nullptr, nullptr, "Meter", "cs_5_0", D3DCOMPILE_OPTIMIZATION_LEVEL3,
                                        0, &b, &err);
        if (err)
            std::fprintf(stderr, "%s\n", static_cast<const char*>(err->GetBufferPointer()));
        Check(hr, "meter HLSL");
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = root.Get();
        pd.CS = { b->GetBufferPointer(), b->GetBufferSize() };
        Check(d->CreateComputePipelineState(&pd, IID_PPV_ARGS(&pipeline)), "meter pipeline");
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 3;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)), "meter descriptors");
        zeros = g.Buffer(bytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        readback = g.Buffer(bytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        void* ptr = nullptr;
        D3D12_RANGE none {0, 0};
        Check(zeros->Map(0, &none, &ptr), "map zero");
        std::memset(ptr, 0, bytes);
        zeros->Unmap(0, nullptr);
        auto buffer = zeros->GetDesc();
        buffer.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        Check(d->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &buffer, D3D12_RESOURCE_STATE_COMMON,
                                          nullptr, IID_PPV_ARGS(&stats)), "meter buffer");
    }

  public:
    bool Record(Gpu& g, UINT64 now, UINT w, UINT h, ID3D12Resource* source, ID3D12Resource* nr,
                ID3D12Resource* output, bool sdr, const wchar_t* shader)
    {
        if (!timer.Due(now, sdr && source && nr && output && w && h))
            return false;
        ID3D12Resource* images[] = { source, nr, output };
        for (auto* r : images)
        {
            auto desc = r->GetDesc();
            auto format = AmdPreSr::ReadFormat(desc.Format);
            if (w > desc.Width || h > desc.Height || desc.SampleDesc.Count != 1 ||
                (format != DXGI_FORMAT_R8G8B8A8_UNORM && format != DXGI_FORMAT_B8G8R8A8_UNORM &&
                 format != DXGI_FORMAT_R16G16B16A16_FLOAT))
                return false;
        }
        if (!root)
            Create(g, shader);
        auto cpu = heap->GetCPUDescriptorHandleForHeapStart();
        for (auto* r : images)
        {
            D3D12_SHADER_RESOURCE_VIEW_DESC view {};
            view.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
            view.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
            view.Texture2D.MipLevels = 1;
            view.Format = AmdPreSr::ReadFormat(r->GetDesc().Format);
            g.device->CreateShaderResourceView(r, &view, cpu);
            cpu.ptr += g.device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        }
        auto* list = g.cmd.Get();
        const UINT constants[] = {w,h,std::min(w,256u),std::min(h,144u),seed++};
        auto* descriptors = heap.Get();
        const auto copy = D3D12_RESOURCE_STATE_COPY_DEST, write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        const auto common = D3D12_RESOURCE_STATE_COMMON;
        Barrier(list, stats.Get(), common, copy);
        list->CopyBufferRegion(stats.Get(), 0, zeros.Get(), 0, bytes);
        Barrier(list, stats.Get(), copy, write);
        list->SetDescriptorHeaps(1, &descriptors);
        list->SetComputeRootSignature(root.Get());
        list->SetPipelineState(pipeline.Get());
        list->SetComputeRootDescriptorTable(0, heap->GetGPUDescriptorHandleForHeapStart());
        list->SetComputeRootUnorderedAccessView(1, stats->GetGPUVirtualAddress());
        list->SetComputeRoot32BitConstants(2, 5, constants, 0);
        list->Dispatch((constants[2]+7)/8, (constants[3]+7)/8, 1);
        Barrier(list, stats.Get(), write, D3D12_RESOURCE_STATE_COPY_SOURCE);
        list->CopyBufferRegion(readback.Get(), 0, stats.Get(), 0, bytes);
        Barrier(list, stats.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, common);
        timer.Recorded(now);
        return true;
    }

    bool Collect(ID3D12Fence* fence, UINT64 submitted, Sample& out)
    {
        if (!timer.pending || !submitted || !fence)
            return false;
        UINT64 done = fence->GetCompletedValue();
        if (done == UINT64_MAX || done < submitted)
            return false;
        D3D12_RANGE range {0, bytes}, none {0, 0};
        void* data = nullptr;
        Check(readback->Map(0, &range, &data), "meter read");
        std::memcpy(out.data(), data, bytes);
        readback->Unmap(0, &none);
        timer.pending = false;
        return true;
    }
};
