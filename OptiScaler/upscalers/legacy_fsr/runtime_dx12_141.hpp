#pragma once
#include "sdk_context141.hpp"
#include "sdk_dispatch_dx12_141.hpp"
#include <memory>
namespace lemmylevni::legacy {
class RuntimeDx12_141 {
 struct Impl;Impl* impl=nullptr;
 explicit RuntimeDx12_141(Impl* p):impl(p){}
 public:
 RuntimeDx12_141(const RuntimeDx12_141&)=delete;
 RuntimeDx12_141& operator=(const RuntimeDx12_141&)=delete;
 ~RuntimeDx12_141();
 // Internal renderer API. Serialize Open with FFX initialization. Retain the
 // returned owner through each recording's submission or explicit discard.
 static std::shared_ptr<RuntimeDx12_141> Open(ID3D12Device*,ID3D12CommandQueue*,
     const SdkContextSpec141&,ContextResult141&);
 RecordResult141 Record(Controller&,const NativeUpscalerGuard&,const LegacyPermit&,
     const Frame&,const Dx12Resources141&,bool requested,
     SrInputContract contract=SrInputContract::EngineMetadata);
 // Exactly after the recorded command list was submitted OR permanently
 // discarded, never while it can be submitted later. A successful present is
 // a real caller result, not inferred from ffxDispatch returning success.
 // Controller::commit remains the renderer's responsibility using its receipt.
 void FinishRecording(bool submitted,bool successfullyPresented);
 // Nonblocking: refuses outstanding recordings/in-flight GPU work. Retry after
 // GPU completion. Never call Close/destruction from DllMain/loader lock.
 bool Close();
 static std::uint64_t QuarantinedOwners();
};
}
