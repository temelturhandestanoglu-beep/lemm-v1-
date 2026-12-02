#pragma once

#include <shaders/Shader_Dx12.h>
#include "PositiveInfinityBytecode.h"

class PositiveInfinityDx12 final : public Shader_Dx12
{
    FrameDescriptorHeap _heaps[4];
    ID3D12Resource* _output = nullptr;

  public:
    explicit PositiveInfinityDx12(ID3D12Device* device) : Shader_Dx12("FSR4 INT8 Positive Infinity", device)
    {
        _init = SetupRootSignature(device, 1, 1, 0) &&
                CreateComputePipeline(device, &_pipelineState, PositiveInfinityBytecode,
                                      sizeof(PositiveInfinityBytecode), nullptr) &&
                InitHeaps(device, _heaps, std::size(_heaps));
    }

    ~PositiveInfinityDx12()
    {
        for (auto& heap : _heaps)
            heap.ReleaseHeaps();
    }

    ID3D12Resource* Dispatch(ID3D12GraphicsCommandList* list, ID3D12Resource* source)
    {
        std::unique_lock lock(_recordingMutex, std::try_to_lock);
        if (!lock || !_init || !source)
            return nullptr;

        const auto desc = source->GetDesc();
        const auto format = TranslateTypelessFormats(desc.Format);
        // Keep the original channel precision and reject shapes the shader cannot read.
        if (desc.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
            desc.DepthOrArraySize != 1 || desc.MipLevels != 1 || desc.SampleDesc.Count != 1 ||
            (format != DXGI_FORMAT_R16G16B16A16_FLOAT && format != DXGI_FORMAT_R32G32B32A32_FLOAT))
            return nullptr;

        D3D12_FEATURE_DATA_FORMAT_SUPPORT support { format };
        if (FAILED(_device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT, &support, sizeof(support))) ||
            !(support.Support2 & D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE))
            return nullptr;

        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        constexpr auto write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        if (!PrepareOutputBuffer103(_device, source, read, &_output,
                                    D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS, 0, 0, format))
            return nullptr;

        auto* heap = AcquireShaderHeap(list, _heaps, std::size(_heaps), {source, _output}, {_output});
        if (!heap)
            return nullptr;

        CreateShaderResourceView(_device, source, heap->GetSrvCPU(0));
        CreateUnorderedAccessView(_device, _output, heap->GetUavCPU(0), 0);
        ID3D12DescriptorHeap* heaps[] = { heap->GetHeapCSU() };
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(_rootSignature);
        list->SetPipelineState(_pipelineState);
        list->SetComputeRootDescriptorTable(0, heap->GetTableGPUStart());

        auto state = read;
        SetBufferState(list, write, _output, &state);
        list->Dispatch(static_cast<UINT>((desc.Width + 15) / 16), (desc.Height + 15) / 16, 1);
        SetBufferState(list, read, _output, &state);
        return _output;
    }
};
