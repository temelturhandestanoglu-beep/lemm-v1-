#pragma once
#include "MotionEvidence.h"
#include <d3d12.h>
#include <wrl/client.h>

namespace AmdPresentExperimental {
struct NativeMotionPair {
    using Receipt=FrameLifecycle::ResourceReceipt;
    Microsoft::WRL::ComPtr<ID3D12Resource> mv,depth;
    Microsoft::WRL::ComPtr<ID3D12Fence> mvFence,depthFence;
    Receipt mvReceipt{},depthReceipt{};
    bool backwardPixels=false,depthReversed=false;
    // The legacy guide encoder expects full-extent backward vectors in pixels and device depth.
    // A different engine convention requires conversion on the owning native integration.
    bool Accept(const FrameLifecycle::FrameIdentity& identity,ID3D12Device* device,ID3D12CommandQueue* queue,
                UINT width,UINT height) const {
        if(!backwardPixels || !mv || !depth || !mvFence || !depthFence ||
           mvReceipt.resource!=reinterpret_cast<std::uintptr_t>(mv.Get()) ||
           depthReceipt.resource!=reinterpret_cast<std::uintptr_t>(depth.Get()) ||
           mvReceipt.completionFence!=reinterpret_cast<std::uintptr_t>(mvFence.Get()) ||
           depthReceipt.completionFence!=reinterpret_cast<std::uintptr_t>(depthFence.Get()))return false;
        if(!MotionEvidence::NativePairReady(identity,mvReceipt,depthReceipt,reinterpret_cast<std::uintptr_t>(queue),
                                           mvFence->GetCompletedValue(),depthFence->GetCompletedValue()))return false;
        for(auto* r:{mv.Get(),depth.Get()}) {
            Microsoft::WRL::ComPtr<ID3D12Device> owner;const auto d=r->GetDesc();
            if(FAILED(r->GetDevice(IID_PPV_ARGS(&owner))) || owner.Get()!=device || d.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
               d.Width!=width || d.Height!=height || d.SampleDesc.Count!=1 || d.DepthOrArraySize!=1 || d.MipLevels!=1)return false;
        }
        return mv->GetDesc().Format==DXGI_FORMAT_R16G16_FLOAT && depth->GetDesc().Format==DXGI_FORMAT_R32_FLOAT;
    }
};
}
