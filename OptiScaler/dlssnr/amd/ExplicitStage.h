#pragma once
#include <d3d12.h>

namespace DlssNr::AmdBridge {
// Full mip-zero stage images. These are pipeline resources, not NGX Color/subrect.
struct ExplicitStage {
    ID3D12Resource* source = nullptr;
    ID3D12Resource* destination = nullptr;
    D3D12_RESOURCE_STATES sourceState = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    D3D12_RESOURCE_STATES destinationState = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    UINT width = 0, height = 0;
};
inline bool ValidStage(const ExplicitStage& f) {
    if(!f.source || !f.destination || f.source==f.destination || !f.width || !f.height)return false;
    const auto a=f.source->GetDesc(), b=f.destination->GetDesc();
    if(a.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || b.Dimension!=a.Dimension ||
       a.DepthOrArraySize!=1 || b.DepthOrArraySize!=1 || a.MipLevels!=1 || b.MipLevels!=1 ||
       a.SampleDesc.Count!=1 || b.SampleDesc.Count!=1 || a.SampleDesc.Quality || b.SampleDesc.Quality ||
       a.Width!=f.width || b.Width!=f.width || a.Height!=f.height || b.Height!=f.height || a.Format!=b.Format)return false;
    switch(a.Format) {
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB: case DXGI_FORMAT_R8G8B8A8_TYPELESS:
    case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB: case DXGI_FORMAT_B8G8R8A8_TYPELESS:
    case DXGI_FORMAT_B8G8R8X8_UNORM: case DXGI_FORMAT_B8G8R8X8_UNORM_SRGB: case DXGI_FORMAT_B8G8R8X8_TYPELESS:
    case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R16G16B16A16_FLOAT:
    case DXGI_FORMAT_R16G16B16A16_UNORM: case DXGI_FORMAT_R16G16B16A16_TYPELESS:
    case DXGI_FORMAT_R32G32B32A32_FLOAT:return true;
    default:return false;
    }
}
inline bool StageDeviceMatches(ID3D12GraphicsCommandList* cmd,const ExplicitStage& f) {
    if(!cmd || !ValidStage(f))return false;
    ID3D12Device *listDevice=nullptr,*sourceDevice=nullptr,*destinationDevice=nullptr;
    const bool ok=SUCCEEDED(cmd->GetDevice(IID_PPV_ARGS(&listDevice))) && listDevice &&
        SUCCEEDED(f.source->GetDevice(IID_PPV_ARGS(&sourceDevice))) && sourceDevice &&
        SUCCEEDED(f.destination->GetDevice(IID_PPV_ARGS(&destinationDevice))) && destinationDevice &&
        listDevice==sourceDevice && listDevice==destinationDevice;
    if(destinationDevice)destinationDevice->Release();
    if(sourceDevice)sourceDevice->Release();
    if(listDevice)listDevice->Release();
    return ok;
}
// Recorded output is not proof of submitted model work. This copy also supplies
// disabled/rejected/network-only fallback and is safe on every recording replay.
inline bool CopyStage(ID3D12GraphicsCommandList* cmd,const ExplicitStage& f) {
    if(!StageDeviceMatches(cmd,f))return false;
    auto barrier=[&](ID3D12Resource* r,D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES b) {
        if(a==b)return;
        D3D12_RESOURCE_BARRIER v{};v.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        v.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,a,b};cmd->ResourceBarrier(1,&v);
    };
    barrier(f.source,f.sourceState,D3D12_RESOURCE_STATE_COPY_SOURCE);
    barrier(f.destination,f.destinationState,D3D12_RESOURCE_STATE_COPY_DEST);
    D3D12_TEXTURE_COPY_LOCATION dst{f.destination,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,{}};
    D3D12_TEXTURE_COPY_LOCATION src{f.source,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,{}};
    cmd->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
    barrier(f.destination,D3D12_RESOURCE_STATE_COPY_DEST,f.destinationState);
    barrier(f.source,D3D12_RESOURCE_STATE_COPY_SOURCE,f.sourceState);
    return true;
}
}
