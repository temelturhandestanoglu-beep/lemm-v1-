#include "pch.h"
#include "AE_Dx12.h"

#include "AE_Common.h"
#include "precompile/AE_Shader.h"
#include "AE_Fallback_Common.h"
#include "precompile/AE_Fallback_Shader.h"

#include <Config.h>
#include <dlssnr/submission/SubmissionTls.h>

using Microsoft::WRL::ComPtr;

static constexpr uint32_t AE_THREADS = 256;
static constexpr uint32_t AE_TILE = 32;

#include "AE_Temporal104.inc"

bool AE_Dx12::CreateRootSignature(ID3D12Device* InDevice)
{
    CD3DX12_DESCRIPTOR_RANGE1 ranges[2];
    ranges[0].Init(D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0);
    ranges[1].Init(D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0);

    // Root constants, so every dispatch has its own values without a constant buffer per frame
    CD3DX12_ROOT_PARAMETER1 rootParameters[2];
    rootParameters[0].InitAsConstants(sizeof(InternalConstants) / sizeof(uint32_t), 0);
    rootParameters[1].InitAsDescriptorTable(_countof(ranges), ranges);

    CD3DX12_VERSIONED_ROOT_SIGNATURE_DESC rootSigDesc {};
    rootSigDesc.Init_1_1(_countof(rootParameters), rootParameters);

    ComPtr<ID3DBlob> errorBlob;
    ComPtr<ID3DBlob> signatureBlob;

    auto hr = D3D12SerializeVersionedRootSignature(&rootSigDesc, &signatureBlob, &errorBlob);

    if (FAILED(hr))
    {
        LOG_ERROR("[{0}] D3D12SerializeVersionedRootSignature error {1:x}", _name, hr);
        return false;
    }

    hr = CreateShaderOwned(&_rootSignature, [&] { return InDevice->CreateRootSignature(0, signatureBlob->GetBufferPointer(), signatureBlob->GetBufferSize(),
                                       IID_PPV_ARGS(&_rootSignature)); });

    if (FAILED(hr))
    {
        LOG_ERROR("[{0}] CreateRootSignature error {1:x}", _name, hr);
        return false;
    }

    return true;
}

bool AE_Dx12::EnsureDataBuffer(uint32_t InElements)
{
    auto& slot = _slots104[_slot104];
    if (slot.data && slot.exposure && slot.elements >= InElements) return true;
    const auto heap = CD3DX12_HEAP_PROPERTIES(D3D12_HEAP_TYPE_DEFAULT);
    const auto dataDesc = CD3DX12_RESOURCE_DESC::Buffer(static_cast<UINT64>(InElements) * sizeof(float), D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    const auto exposureDesc = CD3DX12_RESOURCE_DESC::Tex2D(DXGI_FORMAT_R32_FLOAT, 1, 1, 1, 1, 1, 0, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
    ID3D12Resource* replacementData = nullptr; ID3D12Resource* replacementExposure = nullptr;
    if (FAILED(CreateShaderOwned(&replacementData, [&] { return _device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE,
            &dataDesc, D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&replacementData)); })) ||
        FAILED(CreateShaderOwned(&replacementExposure, [&] { return _device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE,
            &exposureDesc, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, nullptr, IID_PPV_ARGS(&replacementExposure)); })))
    {
        ReleaseShaderOwned(replacementData); ReleaseShaderOwned(replacementExposure); return false;
    }
    ReleaseShaderOwned(slot.data); ReleaseShaderOwned(slot.exposure);
    slot.data = replacementData; slot.exposure = replacementExposure; slot.elements = InElements;
    slot.data->SetName(L"AE_RecordingData"); slot.exposure->SetName(L"AE_RecordingExposure");
    return true;
}

bool AE_Dx12::Dispatch(ID3D12GraphicsCommandList* InCmdList, ID3D12Resource* InColor, uint32_t InRenderWidth,
                       uint32_t InRenderHeight, float InPreExposure, float InDeltaTimeSeconds, bool InReset)
{
    std::unique_lock recordingLock(_recordingMutex, std::try_to_lock);
    if (!recordingLock)
        return false;
    _exposure = nullptr;
    if (!_init || _device == nullptr || InCmdList == nullptr || InColor == nullptr || InRenderWidth == 0 ||
        InRenderHeight == 0)
        return false;

    if (_temporal104 && _temporal104->recovery.load(std::memory_order_acquire)) return false;
    LOG_DEBUG("[{0}] Start!", _name);

    const auto colorDesc = InColor->GetDesc();
    if (InRenderWidth > colorDesc.Width || InRenderHeight > colorDesc.Height ||
        (colorDesc.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)) return false;
    const uint32_t groupCountX = (InRenderWidth - 1) / AE_TILE + 1;
    const uint32_t groupCountY = (InRenderHeight - 1) / AE_TILE + 1;
    const auto groups = static_cast<uint64_t>(groupCountX) * groupCountY;
    if (groups > UINT32_MAX - 2) return false;
    const uint32_t groupCount = static_cast<uint32_t>(groups);

    auto& uses = FrameLifecycle::Dx12::Uses();
    unsigned selected = AE_NUM_OF_HEAPS;
    for (unsigned i = 0; i < AE_NUM_OF_HEAPS; ++i)
        if (_frameHeaps[i].CanRewrite() && (!_slots104[i].data || uses.CanReuse(_slots104[i].data)) &&
            (!_slots104[i].exposure || uses.CanReuse(_slots104[i].exposure))) { selected = i; break; }
    if (selected == AE_NUM_OF_HEAPS) return false;
    _slot104 = selected;
    auto& slot = _slots104[_slot104];
    FrameDescriptorHeap& currentHeap = _frameHeaps[_slot104];
    try
    {
        if (!EnsureDataBuffer(groupCount + 2) || !PrepareTemporal104(InCmdList, currentHeap, InColor)) return false;
    }
    catch (const std::bad_alloc&) { return false; }
    ScopedGpuTime_Dx12 scopedGpuTime(GpuTime.get(), InCmdList);

    CreateShaderResourceView(_device, InColor, currentHeap.GetSrvCPU(0));

    D3D12_UNORDERED_ACCESS_VIEW_DESC dataUav {};
    dataUav.Format = DXGI_FORMAT_UNKNOWN;
    dataUav.ViewDimension = D3D12_UAV_DIMENSION_BUFFER;
    dataUav.Buffer.NumElements = slot.elements;
    dataUav.Buffer.StructureByteStride = sizeof(float);
    _device->CreateUnorderedAccessView(slot.data, nullptr, &dataUav, currentHeap.GetUavCPU(0));

    CreateUnorderedAccessView(_device, slot.exposure, currentHeap.GetUavCPU(1), 0);


    // These transfers travel with the actual game recording. Native queue
    // ordering protects the shared checkpoint; each replay starts/ends at the
    // same resource states and each output remains private to its recording.
    AeBarrier104(InCmdList, _temporal104->history, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE);
    AeBarrier104(InCmdList, slot.data, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
    InCmdList->CopyBufferRegion(slot.data, 0, _temporal104->history, 0, 2 * sizeof(float));
    AeBarrier104(InCmdList, slot.data, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    AeBarrier104(InCmdList, _temporal104->history, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
    AeBarrier104(InCmdList, slot.exposure, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);

    // Previous pass 1 may still be reading the sums
    auto dataBarrier = CD3DX12_RESOURCE_BARRIER::UAV(slot.data);
    InCmdList->ResourceBarrier(1, &dataBarrier);

    ID3D12DescriptorHeap* heaps[] = { currentHeap.GetHeapCSU() };
    InCmdList->SetDescriptorHeaps(_countof(heaps), heaps);

    InCmdList->SetComputeRootSignature(_rootSignature);
    InCmdList->SetPipelineState(_pipelineState);
    InCmdList->SetComputeRootDescriptorTable(1, currentHeap.GetTableGPUStart());

    InternalConstants constants {};
    constants.RenderWidth = InRenderWidth;
    constants.RenderHeight = InRenderHeight;
    constants.GroupCountX = groupCountX;
    constants.GroupCount = groupCount;
    constants.DeltaTime = std::clamp(InDeltaTimeSeconds, 0.0f, 1.0f);
    constants.PreExposure = InPreExposure > 0.0f ? InPreExposure : 1.0f;
    // Without history the scene luma is taken as is instead of adapting from a stale value
    constants.Reset = InReset ? 1 : 0; // Initial validity is resolved at actual Execute.

    // Per tile log luma sums
    constants.PassIndex = 0;
    InCmdList->SetComputeRoot32BitConstants(0, sizeof(constants) / sizeof(uint32_t), &constants, 0);
    InCmdList->Dispatch(groupCountX, groupCountY, 1);

    InCmdList->ResourceBarrier(1, &dataBarrier);

    // Average, temporal adaptation and exposure
    constants.PassIndex = 1;
    InCmdList->SetComputeRoot32BitConstants(0, sizeof(constants) / sizeof(uint32_t), &constants, 0);
    InCmdList->Dispatch(1, 1, 1);

    // PrepareTemporal104 already admitted and retained this private write.
    AeBarrier104(InCmdList, slot.exposure, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    AeBarrier104(InCmdList, slot.data, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
    AeBarrier104(InCmdList, _temporal104->history, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
    InCmdList->CopyBufferRegion(_temporal104->history, 0, slot.data, 0, 2 * sizeof(float));
    AeBarrier104(InCmdList, _temporal104->history, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COMMON);
    AeBarrier104(InCmdList, slot.data, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
    _exposure = slot.exposure;

    return true;
}

bool AE_Dx12::Fallback(ID3D12GraphicsCommandList* list, ID3D12Resource* color, ID3D12Resource* output,
                       uint32_t renderWidth, uint32_t renderHeight)
{
    std::unique_lock recordingLock(_recordingMutex, std::try_to_lock);
    if (!recordingLock || !_fallbackPipeline104 || !list || !color || !output || color == output ||
        !renderWidth || !renderHeight) return false;
    const auto input = color->GetDesc(); const auto target = output->GetDesc();
    if (input.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || target.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
        input.DepthOrArraySize != 1 || target.DepthOrArraySize != 1 || input.SampleDesc.Count != 1 ||
        target.SampleDesc.Count != 1 || renderWidth > input.Width || renderHeight > input.Height ||
        !target.Width || target.Width > UINT32_MAX || !target.Height ||
        (input.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE) ||
        !(target.Flags & D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS)) return false;
    D3D12_FEATURE_DATA_FORMAT_SUPPORT support {TranslateTypelessFormats(target.Format)};
    if (FAILED(_device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT, &support, sizeof(support))) ||
        !(support.Support2 & D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE)) return false;
    auto* heap = AcquireShaderHeap(list, _fallbackHeaps104, AE_NUM_OF_HEAPS,
                                  {color, output, _fallbackPipeline104}, {output});
    if (!heap) return false;
    CreateShaderResourceView(_device, color, heap->GetSrvCPU(0));
    D3D12_UNORDERED_ACCESS_VIEW_DESC nullData {};
    nullData.Format = DXGI_FORMAT_R32_FLOAT; nullData.ViewDimension = D3D12_UAV_DIMENSION_BUFFER;
    nullData.Buffer.NumElements = 1;
    _device->CreateUnorderedAccessView(nullptr, nullptr, &nullData, heap->GetUavCPU(0));
    CreateUnorderedAccessView(_device, output, heap->GetUavCPU(1), 0);
    ID3D12DescriptorHeap* heaps[] = {heap->GetHeapCSU()};
    list->SetDescriptorHeaps(1, heaps); list->SetComputeRootSignature(_rootSignature);
    list->SetPipelineState(_fallbackPipeline104); list->SetComputeRootDescriptorTable(1, heap->GetTableGPUStart());
    InternalConstants constants {};
    constants.RenderWidth = renderWidth; constants.RenderHeight = renderHeight;
    constants.GroupCountX = static_cast<uint32_t>(target.Width); constants.GroupCount = target.Height;
    constants.PassIndex = 2;
    list->SetComputeRoot32BitConstants(0, sizeof(constants) / sizeof(uint32_t), &constants, 0);
    list->Dispatch((constants.GroupCountX + 15) / 16, (constants.GroupCount + 15) / 16, 1);
    return true;
}

AE_Dx12::AE_Dx12(std::string InName, ID3D12Device* InDevice) : Shader_Dx12(InName, InDevice)
{
    if (InDevice == nullptr)
    {
        LOG_ERROR("InDevice is nullptr!");
        return;
    }

    LOG_DEBUG("{0} start!", _name);

    if (!CreateRootSignature(InDevice))
    {
        LOG_ERROR("Failed to create root signature");
        return;
    }

    if (!CreateComputePipeline(InDevice, &_pipelineState, AE_cso, sizeof(AE_cso), aeShader.c_str()))
    {
        LOG_ERROR("[{0}] Failed to create compute pipeline", _name);
        return;
    }

    ScopedSkipHeapCapture skipHeapCapture {};

    if (!CreateComputePipeline(InDevice, &_fallbackPipeline104, AE_Fallback_cso, sizeof(AE_Fallback_cso), aeFallbackShader104))
        return;

    for (int i = 0; i < AE_NUM_OF_HEAPS; i++)
    {
        if (!_frameHeaps[i].Initialize(InDevice, 1, 2, 0))
        {
            LOG_ERROR("[{0}] Failed to init heap", _name);
            return;
        }
        if (!_fallbackHeaps104[i].Initialize(InDevice, 1, 2, 0)) return;
    }

    _init = true;
}

AE_Dx12::~AE_Dx12()
{
    if (State::Instance().isShuttingDown)
        return;

    for (int i = 0; i < AE_NUM_OF_HEAPS; i++)
    {
        _frameHeaps[i].ReleaseHeaps();
        _fallbackHeaps104[i].ReleaseHeaps();
    }
    ReleaseShaderOwned(_fallbackPipeline104);

    _exposure = nullptr;
    for (auto& slot : _slots104) { ReleaseShaderOwned(slot.data); ReleaseShaderOwned(slot.exposure); }
    _temporal104.reset();
}
