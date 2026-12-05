// Lemmylevni 2.0 (GPL-3.0). Not built with the precompiled header, like the legacy_motion sources it drives.
#include "F5Flow.h"
#include <d3dcompiler.h>
#include <cstring>
#include <cmath>

using Microsoft::WRL::ComPtr;

namespace AmdPresentExperimental
{
namespace
{
void Barrier(ID3D12GraphicsCommandList* list, ID3D12Resource* resource, D3D12_RESOURCE_STATES before,
             D3D12_RESOURCE_STATES after)
{
    D3D12_RESOURCE_BARRIER b {};
    b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    b.Transition = { resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after };
    list->ResourceBarrier(1, &b);
}

// The trust mask's guide motion (RGBA16F, full resolution, xy in pixels, previous minus current) into the Context's
// R16G16_FLOAT motion. A value that is not finite or longer than the picture is written as no motion.
constexpr const char* kCopyShader = R"(
Texture2D<float4> sourceMotion : register(t0);
RWTexture2D<float2> targetMotion : register(u0);
cbuffer Size : register(b0) { uint width, height; }
[numthreads(8,8,1)] void main(uint3 p : SV_DispatchThreadID) {
    if (p.x >= width || p.y >= height) return;
    float2 v = sourceMotion.Load(int3(p.xy, 0)).xy;
    bool ok = all(isfinite(v)) && all(abs(v) <= float2(width, height));
    targetMotion[p.xy] = ok ? v : float2(0, 0);
}
)";
} // namespace

bool F5Flow::Init(ID3D12Device* device)
{
    if (ready_ || failed_)
        return ready_;
    failed_ = true;
    device_ = device;
    error_ = "F5 initialization failed";
    if (!device)
        return false;
    if (!flow_.Init(device))
    {
        error_ = "F5 optical flow: " + flow_.Error();
        return false;
    }
    if (!trust_.Init(device))
    {
        error_ = "F5 trust mask: " + trust_.Error();
        return false;
    }
    D3D12_DESCRIPTOR_HEAP_DESC hd {};
    hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
    hd.NumDescriptors = 2;
    hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    if (FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap_))))
        return false;
    D3D12_DESCRIPTOR_RANGE ranges[2] {};
    ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
    ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 1 };
    D3D12_ROOT_PARAMETER params[2] {};
    params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    params[0].DescriptorTable = { 2, ranges };
    params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
    params[1].Constants = { 0, 0, 2 };
    D3D12_ROOT_SIGNATURE_DESC rd {};
    rd.NumParameters = 2;
    rd.pParameters = params;
    ComPtr<ID3DBlob> sig, code, messages;
    if (FAILED(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &sig, &messages)) ||
        FAILED(device->CreateRootSignature(0, sig->GetBufferPointer(), sig->GetBufferSize(), IID_PPV_ARGS(&root_))))
        return false;
    if (FAILED(D3DCompile(kCopyShader, std::strlen(kCopyShader), "F5 guide copy", nullptr, nullptr, "main", "cs_5_0",
                          D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &messages)))
    {
        if (messages)
            error_.assign(static_cast<const char*>(messages->GetBufferPointer()), messages->GetBufferSize());
        return false;
    }
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
    pd.pRootSignature = root_.Get();
    pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
    if (FAILED(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&copy_))))
        return false;
    D3D12_HEAP_PROPERTIES hp {};
    hp.Type = D3D12_HEAP_TYPE_READBACK;
    D3D12_RESOURCE_DESC desc {};
    desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width = 256;
    desc.Height = 1;
    desc.DepthOrArraySize = desc.MipLevels = 1;
    desc.SampleDesc.Count = 1;
    desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    if (FAILED(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &desc, D3D12_RESOURCE_STATE_COPY_DEST,
                                               nullptr, IID_PPV_ARGS(&cutReadback_))))
        return false;
    ready_ = true;
    failed_ = false;
    error_.clear();
    return true;
}

bool F5Flow::ReadSceneCut()
{
    if (!cutRecorded_ || !cutReadback_)
        return false;
    cutRecorded_ = false;
    void* data = nullptr;
    const D3D12_RANGE range { 0, sizeof(UINT) };
    if (FAILED(cutReadback_->Map(0, &range, &data)) || !data)
        return false;
    UINT flag = 0;
    std::memcpy(&flag, data, sizeof(flag));
    const D3D12_RANGE written { 0, 0 };
    cutReadback_->Unmap(0, &written);
    return flag != 0;
}

void F5Flow::Reset()
{
    flow_.Reset();
    trust_.Reset();
    cutRecorded_ = false;
}

bool F5Flow::Record(ID3D12GraphicsCommandList* list, ID3D12Resource* colour, DXGI_FORMAT format,
                    ID3D12Resource* depth, bool depthReversed, ID3D12Resource* motion, UINT width, UINT height,
                    const Settings& settings)
{
    if (!ready_ || failed_ || !list || !colour || !motion || !width || !height)
        return false;
    auto& tuning = flow_.Tuning();
    tuning.cameraPrior = settings.camera;
    tuning.transientCutGuard = false;
    tuning.lookWeights = settings.edges;
    tuning.depthMatching = settings.edges;
    tuning.stillFrames = settings.stillHud ? 8 : 0;
    auto& mask = trust_.Tuning();
    mask.nrLocalConfidence = false;
    mask.nrExposureGuard = false;
    mask.guideSurface = settings.edges;
    mask.uncoverBackground = settings.background;

    if (!flow_.Dispatch(list, colour, format, depth, DXGI_FORMAT_R32_FLOAT, depthReversed,
                        OpticalFlowDx12::Encoding::Srgb))
    {
        error_ = "F5 optical flow: " + flow_.Error();
        failed_ = true;
        return false;
    }
    // The scene-cut flag rests in the shader-read state; its first texel is the cut, read after the frame finished.
    if (auto flag = flow_.SceneCutFlag())
    {
        Barrier(list, flag, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION src {}, dst {};
        src.pResource = flag;
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource = cutReadback_.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Footprint = { DXGI_FORMAT_R32_UINT, 2, 1, 1, 256 };
        list->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(list, flag, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        cutRecorded_ = true;
    }
    if (!flow_.FlowValid())
        return false;

    TrustMaskDx12::Inputs inputs {};
    inputs.flow = flow_.Flow();
    inputs.flowWidth = flow_.FlowWidth();
    inputs.flowHeight = flow_.FlowHeight();
    inputs.lumaNow = flow_.LumaOfLastFrame();
    inputs.lumaBefore = flow_.LumaOfFrameBefore();
    inputs.sceneCut = flow_.SceneCutFlag();
    if (depth)
    {
        inputs.depths[0] = depth;
        inputs.depthCount = 1;
        inputs.depthFormat = DXGI_FORMAT_R32_FLOAT;
        inputs.depthWidth = width;
        inputs.depthHeight = height;
        inputs.depthReversed = depthReversed;
    }
    if (!trust_.Dispatch(list, inputs) || !trust_.BuildGuides(list, inputs, width, height) || !trust_.GuideMotion())
    {
        error_ = "F5 trust mask: " + trust_.Error();
        failed_ = true;
        return false;
    }

    auto cpu = heap_->GetCPUDescriptorHandleForHeapStart();
    const auto stride = device_->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    D3D12_SHADER_RESOURCE_VIEW_DESC srv {};
    srv.Format = DXGI_FORMAT_R16G16B16A16_FLOAT;
    srv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
    srv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
    srv.Texture2D.MipLevels = 1;
    device_->CreateShaderResourceView(trust_.GuideMotion(), &srv, cpu);
    cpu.ptr += stride;
    D3D12_UNORDERED_ACCESS_VIEW_DESC uav {};
    uav.Format = DXGI_FORMAT_R16G16_FLOAT;
    uav.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
    device_->CreateUnorderedAccessView(motion, nullptr, &uav, cpu);
    ID3D12DescriptorHeap* heaps[] = { heap_.Get() };
    list->SetDescriptorHeaps(1, heaps);
    list->SetComputeRootSignature(root_.Get());
    list->SetPipelineState(copy_.Get());
    const UINT size[] = { width, height };
    list->SetComputeRoot32BitConstants(1, 2, size, 0);
    list->SetComputeRootDescriptorTable(0, heap_->GetGPUDescriptorHandleForHeapStart());
    Barrier(list, motion, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    list->Dispatch((width + 7) / 8, (height + 7) / 8, 1);
    Barrier(list, motion, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    return true;
}
} // namespace AmdPresentExperimental
