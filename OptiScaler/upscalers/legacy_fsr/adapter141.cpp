#include "adapter141.hpp"
namespace lemmylevni::legacy {
Inspection141 InspectFinalImage141(const FinalImage141& s) {
    Inspection141 out;
    using T=DlssNr::LegacyFrame::Transport;
    switch(s.transport) {
    case T::Dx9: out.origin=Backend::DX9;break;
    case T::Dx11: out.origin=Backend::DX11;break;
    case T::Dx12: out.origin=Backend::DX12;break;
    case T::OpenGL: out.origin=Backend::OpenGL;break;
    case T::Vulkan: out.origin=Backend::Vulkan;break;
    case T::Dx9Host: // D3D9 OR DXGI OR GL may arrive through this x64 host.
    case T::Unknown: break;
    }
    auto& f=out.frame;
    f.streamId=s.source.identity;
    f.epoch=s.source.generation;
    f.frameId=s.frameId;
    f.deviceId=s.deviceId;
    f.consumerQueueId=s.queueId;
    f.display=s.output;
    // All callers of this adapter observe the existing D3D12 consumer. This
    // does not claim the original game is D3D12 or that a transfer is complete.
    f.backend=Backend::DX12;
    using Transfer=DlssNr::LegacyFrame::Transfer;
    if(s.source.transfer==Transfer::Sdr || s.source.transfer==Transfer::CompatibleSdr)
        f.transfer=ColorTransfer::Srgb;
    out.capturedDepth=s.capturedDepth;
    out.estimatedFlow=s.estimatedFlow;
    if(s.estimatedFlow) f.motion.provenance=Provenance::ImageEstimated;
    // Positive native evidence is useful; absence never proves legacy ownership.
    if(s.nativeObserved) f.ownership=UpscalerOwnership::NativePresent;
    // A captured depth texture is a candidate, not verified camera geometry.
    // Missing render size, exposure, projection, jitter, HUD and resource/fence
    // evidence deliberately remain unknown. No native SR dispatch is possible.
    Controller controller;
    Request request;request.superResolution=true;
    const auto decision=controller.evaluate(f,Capabilities{},request);
    out.decision={decision.sr,decision.fgEligible,decision.srReasons};
    return out;
}
}
