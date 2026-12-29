#include "pch.h"
#include "RegionConvert_Dx12.h"

#include <State.h>

#include "precompile/region_convert_Shader.h"

bool RegionConvert_Dx12::EnsureBuffer(uint32_t width, uint32_t height, DXGI_FORMAT format)
{
    if (_buffer != nullptr)
    {
        const auto desc = _buffer->GetDesc();

        if (desc.Width == width && desc.Height == height && desc.Format == format)
            return true;

        // Command lists in flight can still use it
        DeferredRelease::Release(_buffer);
    }

    const auto desc =
        CD3DX12_RESOURCE_DESC::Tex2D(format, width, height, 1, 1, 1, 0, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    const auto heapProps = CD3DX12_HEAP_PROPERTIES(D3D12_HEAP_TYPE_DEFAULT);

    _bufferState = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    const auto result = _device->CreateCommittedResource(&heapProps, D3D12_HEAP_FLAG_NONE, &desc, _bufferState, nullptr,
                                                         IID_PPV_ARGS(&_buffer));

    if (result != S_OK)
    {
        LOG_ERROR("[{0}] CreateCommittedResource error {1:X}", _name, (UINT) result);
        _buffer = nullptr;
        return false;
    }

    _buffer->SetName(L"RegionConvert_Buffer");
    LOG_DEBUG("[{0}] Created {1}x{2}, format: {3}", _name, width, height, (UINT) format);

    return true;
}

ID3D12Resource* RegionConvert_Dx12::Dispatch(ID3D12GraphicsCommandList* InCmdList, ID3D12Resource* InResource,
                                             ID3D12Resource* InField, const RegionConvertParams& InParams,
                                             uint32_t InWidth, uint32_t InHeight, DXGI_FORMAT InFormat)
{
    if (!_init || InCmdList == nullptr || InResource == nullptr || InWidth == 0 || InHeight == 0)
        return nullptr;

    if (InField == nullptr && InParams.mode != RegionConvertMode::Copy)
        return nullptr;

    for (auto* input : { InResource, InField })
    {
        if (input == nullptr)
            continue;
        const auto desc = input->GetDesc();
        if (desc.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || desc.SampleDesc.Count != 1 ||
            desc.DepthOrArraySize != 1 || (desc.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE))
            return nullptr;
    }

    if (!EnsureBuffer(InWidth, InHeight, InFormat))
        return nullptr;

    _counter = (_counter + 1) % NumOfHeaps;
    FrameDescriptorHeap& currentHeap = _frameHeaps[_counter];

    const auto sourceFormat = InResource->GetDesc().Format;
    const auto view = sourceFormat == DXGI_FORMAT_R10G10B10A2_TYPELESS ? DXGI_FORMAT_R10G10B10A2_UNORM
                     : sourceFormat == DXGI_FORMAT_R16_TYPELESS ? DXGI_FORMAT_R16_UNORM
                                                                : DXGI_FORMAT_UNKNOWN;
    CreateShaderResourceView(_device, InResource, currentHeap.GetSrvCPU(0), view);

    // Distortion fields are signed. A copy doesn't read one, but the table needs a valid view.
    const bool typelessField = InField != nullptr && InField->GetDesc().Format == DXGI_FORMAT_R8G8B8A8_TYPELESS;
    CreateShaderResourceView(_device, InField != nullptr ? InField : InResource, currentHeap.GetSrvCPU(1),
                             typelessField ? DXGI_FORMAT_R8G8B8A8_SNORM : InField ? DXGI_FORMAT_UNKNOWN : view);

    CreateUnorderedAccessView(_device, _buffer, currentHeap.GetUavCPU(0), 0);

    auto& constants = _constants[_counter];
    if (constants == nullptr)
    {
        const auto heap = CD3DX12_HEAP_PROPERTIES(D3D12_HEAP_TYPE_UPLOAD);
        const auto desc = CD3DX12_RESOURCE_DESC::Buffer(sizeof(InternalParams));
        if (FAILED(_device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc,
                                                    D3D12_RESOURCE_STATE_GENERIC_READ, nullptr,
                                                    IID_PPV_ARGS(&constants))))
            return nullptr;
    }

    if (!CreateConstantsBuffer(_device, constants, InternalParams { InParams }, currentHeap.GetCbvCPU(0)))
    {
        LOG_ERROR("[{0}] Failed to create a constants buffer", _name);
        return nullptr;
    }

    SetBufferState(InCmdList, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, _buffer, &_bufferState);

    ID3D12DescriptorHeap* heaps[] = { currentHeap.GetHeapCSU() };
    InCmdList->SetDescriptorHeaps(_countof(heaps), heaps);

    InCmdList->SetComputeRootSignature(_rootSignature);
    InCmdList->SetPipelineState(_pipelineState);
    InCmdList->SetComputeRootDescriptorTable(0, currentHeap.GetTableGPUStart());

    InCmdList->Dispatch((InWidth + InNumThreadsX - 1) / InNumThreadsX, (InHeight + InNumThreadsY - 1) / InNumThreadsY,
                        1);

    SetBufferState(InCmdList, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, _buffer, &_bufferState);

    return _buffer;
}

RegionConvert_Dx12::RegionConvert_Dx12(std::string InName, ID3D12Device* InDevice) : Shader_Dx12(InName, InDevice)
{
    if (InDevice == nullptr)
    {
        LOG_ERROR("InDevice is nullptr!");
        return;
    }

    LOG_DEBUG("{0} start!", _name);

    if (!SetupRootSignature(InDevice, 2, 1, 1))
    {
        LOG_ERROR("[{0}] Failed to setup root signature", _name);
        return;
    }

    if (!CreateComputePipeline(InDevice, &_pipelineState, region_convert_cso, sizeof(region_convert_cso),
                               regionConvertCode.c_str()))
    {
        LOG_ERROR("[{0}] Failed to create compute pipeline", _name);
        return;
    }

    _init = InitHeaps(InDevice, _frameHeaps, NumOfHeaps);
}

RegionConvert_Dx12::~RegionConvert_Dx12()
{
    if (State::Instance().isShuttingDown)
        return;

    for (auto& heap : _frameHeaps)
        heap.ReleaseHeaps();

    for (auto& constants : _constants)
        DeferredRelease::Release(constants);

    DeferredRelease::Release(_buffer);
}
