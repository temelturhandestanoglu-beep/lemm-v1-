#include "pch.h"
#include "RUI_Dx12.h"

#include "RUI_Common.h"
#include "precompile/render_ui_PShader.h"
#include "precompile/render_ui_VShader.h"
#include "precompile/render_ui_pm_PShader.h"
#include "precompile/render_ui_pm_VShader.h"

#include <Config.h>

using Microsoft::WRL::ComPtr;

void RUI_Dx12::ResourceBarrier(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* resource,
                               D3D12_RESOURCE_STATES beforeState, D3D12_RESOURCE_STATES afterState)
{
    if (beforeState == afterState)
        return;

    D3D12_RESOURCE_BARRIER barrier = {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition.pResource = resource;
    barrier.Transition.StateBefore = beforeState;
    barrier.Transition.StateAfter = afterState;
    barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    cmdList->ResourceBarrier(1, &barrier);
}

RUI_Dx12::RUI_Dx12(std::string InName, ID3D12Device* InDevice, bool preMultipliedAlpha) : Shader_Dx12(InName, InDevice)
{
    _pm = preMultipliedAlpha;

    CD3DX12_STATIC_SAMPLER_DESC sampler(0);
    sampler.Filter = D3D12_FILTER_MIN_MAG_MIP_POINT;
    sampler.ShaderVisibility = D3D12_SHADER_VISIBILITY_PIXEL;
    sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;

    if (!SetupRootSignature(InDevice, 2, 0, 0, 1, 0, 1, &sampler))
    {
        LOG_ERROR("Failed to setup root signature");
        return;
    }

    _init = InitHeaps(InDevice, _frameHeaps, BUFFER_COUNT);
}

bool RUI_Dx12::EnsurePipeline(DXGI_FORMAT format)
{
    if (_pipelineState && _pipelineFormat == format)
        return true;

    // Compile shaders
    ComPtr<ID3DBlob> vs, ps;

    D3D12_GRAPHICS_PIPELINE_STATE_DESC graphicsPsoDesc {};
    graphicsPsoDesc.pRootSignature = _rootSignature;

    // The legacy render_ui shader consumes premultiplied RGB. The _pm asset applies alpha itself.
    if (Config::Instance()->UsePrecompiledShaders.value_or_default())
    {
        if (_pm)
        {
            graphicsPsoDesc.VS =
                CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_VS_cso), sizeof(render_ui_VS_cso));
            graphicsPsoDesc.PS =
                CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_PS_cso), sizeof(render_ui_PS_cso));
        }
        else
        {
            graphicsPsoDesc.VS = CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_pm_VS_cso),
                                                         sizeof(render_ui_pm_VS_cso));
            graphicsPsoDesc.PS = CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_pm_PS_cso),
                                                         sizeof(render_ui_pm_PS_cso));
        }
    }
    else
    {
        if (_pm)
        {
            vs.Attach(CompileShader(ruiCode.c_str(), "VSMain", "vs_5_1"));
            if (vs != nullptr)
                graphicsPsoDesc.VS = { vs->GetBufferPointer(), vs->GetBufferSize() };
            else
                graphicsPsoDesc.VS =
                    CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_VS_cso), sizeof(render_ui_VS_cso));

            ps.Attach(CompileShader(ruiCode.c_str(), "PSMain", "ps_5_1"));
            if (ps != nullptr)
                graphicsPsoDesc.PS = { ps->GetBufferPointer(), ps->GetBufferSize() };
            else
                graphicsPsoDesc.PS =
                    CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_PS_cso), sizeof(render_ui_PS_cso));
        }
        else
        {
            vs.Attach(CompileShader(ruipmCode.c_str(), "VSMain", "vs_5_1"));
            if (vs != nullptr)
                graphicsPsoDesc.VS = { vs->GetBufferPointer(), vs->GetBufferSize() };
            else
                graphicsPsoDesc.VS = CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_pm_VS_cso),
                                                             sizeof(render_ui_pm_VS_cso));

            ps.Attach(CompileShader(ruipmCode.c_str(), "PSMain", "ps_5_1"));
            if (ps != nullptr)
                graphicsPsoDesc.PS = { ps->GetBufferPointer(), ps->GetBufferSize() };
            else
                graphicsPsoDesc.PS = CD3DX12_SHADER_BYTECODE(reinterpret_cast<const void*>(render_ui_pm_PS_cso),
                                                             sizeof(render_ui_pm_PS_cso));
        }
    }

    graphicsPsoDesc.BlendState = CD3DX12_BLEND_DESC(D3D12_DEFAULT);
    graphicsPsoDesc.RasterizerState = CD3DX12_RASTERIZER_DESC(D3D12_DEFAULT);
    graphicsPsoDesc.DepthStencilState = CD3DX12_DEPTH_STENCIL_DESC(D3D12_DEFAULT);
    graphicsPsoDesc.DepthStencilState.DepthEnable = FALSE;
    graphicsPsoDesc.SampleMask = UINT_MAX;
    graphicsPsoDesc.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
    graphicsPsoDesc.NumRenderTargets = 1;
    graphicsPsoDesc.RTVFormats[0] = format;
    graphicsPsoDesc.SampleDesc = { 1, 0 };

    ID3D12PipelineState* replacement = nullptr;
    auto result = CreateShaderOwned(&replacement, [&] { return _device->CreateGraphicsPipelineState(&graphicsPsoDesc, IID_PPV_ARGS(&replacement)); });
    if (result != S_OK)
    {
        LOG_ERROR("CreateGraphicsPipelineState error: {:X}", (unsigned long) result);
        return false;
    }
    ReleaseShaderOwned(_pipelineState);
    _pipelineState = replacement;
    _pipelineFormat = format;
    return true;
}

namespace
{
bool IsSingleSample2D(const D3D12_RESOURCE_DESC& desc)
{
    return desc.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && desc.DepthOrArraySize == 1 &&
           desc.SampleDesc.Count == 1;
}

bool Contains(const D3D12_RESOURCE_DESC& desc, UINT left, UINT top, UINT64 width, UINT height)
{
    return width && height && left <= desc.Width && top <= desc.Height &&
           width <= desc.Width - left && height <= desc.Height - top;
}

void CopyRegion(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* destination, ID3D12Resource* source,
                UINT left, UINT top, UINT width, UINT height)
{
    const CD3DX12_TEXTURE_COPY_LOCATION dst(destination, 0u), src(source, 0u);
    const D3D12_BOX box { left, top, 0, left + width, top + height, 1 };
    cmdList->CopyTextureRegion(&dst, 0, 0, 0, &src, &box);
}
} // namespace

bool RUI_Dx12::Dispatch(IDXGISwapChain3* sc, ID3D12GraphicsCommandList* cmdList, ID3D12Resource* ui,
                        D3D12_RESOURCE_STATES state, UINT recordingSlot, RuiRegion region, PresentDrawResources& resources)
{
    std::unique_lock recordingLock(_recordingMutex, std::try_to_lock);
    if (!recordingLock)
        return false;
    if (!sc || !cmdList || !ui || !_init || recordingSlot >= BUFFER_COUNT)
        return false;

    ComPtr<ID3D12Resource> scBuffer;
    const UINT scIndex = sc->GetCurrentBackBufferIndex();
    auto result = sc->GetBuffer(scIndex, IID_PPV_ARGS(&scBuffer));
    if (result != S_OK)
    {
        LOG_ERROR("sc->GetBuffer({}) error: {:X}", scIndex, (unsigned long) result);
        return false;
    }

    const auto backDesc = scBuffer->GetDesc();
    const auto uiDesc = ui->GetDesc();
    if (!IsSingleSample2D(uiDesc) || !IsSingleSample2D(backDesc) || ui == scBuffer.Get() ||
        !(backDesc.Flags & D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET))
        return false;

    // A missing tag denotes the whole display. An explicit tag denotes its own
    // one-to-one source and output rectangles, even when both origins differ.
    if (!region.width && !region.height && !region.left && !region.top && !region.targetLeft && !region.targetTop)
    {
        if (uiDesc.Width != backDesc.Width || uiDesc.Height != backDesc.Height)
            return false;
        region.width = backDesc.Width;
        region.height = backDesc.Height;
    }
    if (!Contains(uiDesc, region.left, region.top, region.width, region.height) ||
        !Contains(backDesc, region.targetLeft, region.targetTop, region.width, region.height))
        return false;

    const UINT width = static_cast<UINT>(region.width);
    const UINT height = region.height;
    const bool copyUi = uiDesc.Width != width || uiDesc.Height != height ||
                        (uiDesc.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE);
    auto& background = _buffer[recordingSlot];
    auto& croppedUi = _uiBuffer[recordingSlot];
    const auto copyState = D3D12_RESOURCE_STATE_COPY_DEST;
    const auto sampleState = D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    if (!EnsurePipeline(TranslateTypelessFormats(backDesc.Format)) ||
        !Shader_Dx12::CreateBufferResource(_device, scBuffer.Get(), copyState, &background,
                                          D3D12_RESOURCE_FLAG_NONE, width, height) ||
        (copyUi && !Shader_Dx12::CreateBufferResource(_device, ui, copyState, &croppedUi,
                                                      D3D12_RESOURCE_FLAG_NONE, width, height)))
        return false;

    FrameDescriptorHeap& currentHeap = _frameHeaps[recordingSlot];
    // SCRecording owns the native backbuffer's queue order and allocator fence.
    // The mutable private copies still need their exact recording admission.
    if (!KeepShaderRecording(cmdList, currentHeap, {background, ui, copyUi ? croppedUi : nullptr, scBuffer.Get()},
                             {background, copyUi ? croppedUi : nullptr}))
        return false;

    ResourceBarrier(cmdList, scBuffer.Get(), D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_COPY_SOURCE);
    if (backDesc.Width == width && backDesc.Height == height)
        cmdList->CopyResource(background, scBuffer.Get());
    else
        CopyRegion(cmdList, background, scBuffer.Get(), region.targetLeft, region.targetTop, width, height);
    ResourceBarrier(cmdList, scBuffer.Get(), D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_RENDER_TARGET);
    ResourceBarrier(cmdList, background, copyState, sampleState);

    if (copyUi)
    {
        ResourceBarrier(cmdList, ui, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
        CopyRegion(cmdList, croppedUi, ui, region.left, region.top, width, height);
        ResourceBarrier(cmdList, ui, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
        ResourceBarrier(cmdList, croppedUi, copyState, sampleState);
    }
    else
        ResourceBarrier(cmdList, ui, state, sampleState);

    // All draw resources were atomically retained by KeepShaderRecording above.

    // A float4 shader samples the normalized view of typeless RGB10A2 colour.
    const auto uiFormat = uiDesc.Format == DXGI_FORMAT_R10G10B10A2_TYPELESS ? DXGI_FORMAT_R10G10B10A2_UNORM
                                                                             : DXGI_FORMAT_UNKNOWN;
    CreateShaderResourceView(_device, copyUi ? croppedUi : ui, currentHeap.GetSrvCPU(0), uiFormat);
    CreateShaderResourceView(_device, background, currentHeap.GetSrvCPU(1));
    CreateRenderTargetView(_device, scBuffer.Get(), currentHeap.GetRtvCPU(0), 0);

    ID3D12DescriptorHeap* heaps[] = { currentHeap.GetHeapCSU() };
    cmdList->SetDescriptorHeaps(_countof(heaps), heaps);

    cmdList->SetGraphicsRootSignature(_rootSignature);
    cmdList->SetPipelineState(_pipelineState);

    cmdList->SetGraphicsRootDescriptorTable(0, currentHeap.GetTableGPUStart());

    // Set RTV, viewport, scissor
    D3D12_CPU_DESCRIPTOR_HANDLE rtvHandles[] = { currentHeap.GetRtvCPU(0) };
    cmdList->OMSetRenderTargets(_countof(rtvHandles), rtvHandles, true, nullptr);

    D3D12_VIEWPORT vp {};
    vp.TopLeftX = static_cast<FLOAT>(region.targetLeft);
    vp.TopLeftY = static_cast<FLOAT>(region.targetTop);
    vp.Width = static_cast<FLOAT>(width);
    vp.Height = static_cast<FLOAT>(height);
    vp.MinDepth = 0.0f;
    vp.MaxDepth = 1.0f;
    cmdList->RSSetViewports(1, &vp);

    D3D12_RECT rect { static_cast<LONG>(region.targetLeft), static_cast<LONG>(region.targetTop),
                      static_cast<LONG>(region.targetLeft + width), static_cast<LONG>(region.targetTop + height) };
    cmdList->RSSetScissorRects(1, &rect);

    // Fullscreen triangle
    cmdList->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    cmdList->DrawInstanced(3, 1, 0, 0);

    ResourceBarrier(cmdList, scBuffer.Get(), D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_PRESENT);

    // Scratch resources have the same state before and after each recording.
    // A discarded list therefore cannot invalidate the next recording's barriers.
    ResourceBarrier(cmdList, background, sampleState, copyState);
    if (copyUi)
        ResourceBarrier(cmdList, croppedUi, sampleState, copyState);
    else
        ResourceBarrier(cmdList, ui, sampleState, state);

    return true;
}

RUI_Dx12::~RUI_Dx12()
{
    if (State::Instance().isShuttingDown)
        return;

    ReleaseShaderOwned(_rootSignature);
    ReleaseShaderOwned(_constantBuffer);

    for (int i = 0; i < BUFFER_COUNT; i++)
    {
        _frameHeaps[i].ReleaseHeaps();
        ReleaseShaderOwned(_buffer[i]);
        ReleaseShaderOwned(_uiBuffer[i]);
    }
}
