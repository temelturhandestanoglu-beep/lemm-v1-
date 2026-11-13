#include "runtime_dx12_141.hpp"
#include "runtime_binding141.hpp"
#include "../../../external/fsr-sdk-2.4.0-recording/api/include/dx12/ffx_api_dx12.h"
#include <wrl/client.h>
#include <atomic>
#include <mutex>
#include <limits>
namespace lemmylevni::legacy {
namespace {std::atomic_uint64_t quarantined{0};}
struct RuntimeDx12_141::Impl {
 RuntimeBinding141 dll{};SdkLifecycleApi141 api{};SdkContextStorage141 storage;
 ffxCreateBackendDX12Desc backend{};
 Microsoft::WRL::ComPtr<ID3D12Device> device;
 Microsoft::WRL::ComPtr<ID3D12CommandQueue> queue;
 Microsoft::WRL::ComPtr<ID3D12Fence> fence;
 std::mutex mutex;uint64_t signalValue=0;bool pending=false,recordSucceeded=false,closing=false,poisoned=false;
 ~Impl(){if(dll.module&&dll.release)dll.release(dll.module);}
};
std::shared_ptr<RuntimeDx12_141> RuntimeDx12_141::Open(ID3D12Device* device,ID3D12CommandQueue* queue,
 const SdkContextSpec141& spec,ContextResult141& result){
 result={ContextStatus141::Invalid,FFX_API_RETURN_ERROR_PARAMETER};
 if(!device||!queue||spec.device!=device||spec.queue!=queue||queue->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT)return {};
 Microsoft::WRL::ComPtr<IUnknown> a,b;
 if(FAILED(device->QueryInterface(IID_PPV_ARGS(&a)))||FAILED(queue->GetDevice(IID_PPV_ARGS(&b)))||a.Get()!=b.Get())return {};
 auto p=std::make_unique<Impl>();p->device=device;p->queue=queue;
 if(FAILED(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&p->fence)))){
  result={ContextStatus141::SdkFailure,FFX_API_RETURN_ERROR_RUNTIME_ERROR};return {};
 }
 if(!RetainRuntimeDx12_141(p->dll)){result={ContextStatus141::SdkFailure,FFX_API_RETURN_NO_PROVIDER};return {};}
 if(p->dll.createBytes!=sizeof(ffxCreateContextDescUpscale)||p->dll.dispatchBytes!=sizeof(ffxDispatchDescUpscale)||
    p->dll.providerBytes!=sizeof(ffxQueryGetProviderVersion)||p->dll.versionsBytes!=sizeof(ffxQueryDescGetVersions)||
    p->dll.backendBytes!=sizeof(ffxCreateBackendDX12Desc)){result={ContextStatus141::Invalid,FFX_API_RETURN_ERROR_PARAMETER};return {};}
 p->api={reinterpret_cast<PfnFfxCreateContext>(p->dll.create),reinterpret_cast<PfnFfxDestroyContext>(p->dll.destroy),
         reinterpret_cast<PfnFfxQuery>(p->dll.query),reinterpret_cast<PfnFfxDispatch>(p->dll.dispatch)};
 p->backend.header.type=FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;p->backend.device=device;
 result=CreateContext141(p->storage,spec,&p->backend.header,p->api);
 if(result.status!=ContextStatus141::Ready){
  if(p->storage.binding.context){++quarantined;(void)p.release();}
  return {};
 }
 return std::shared_ptr<RuntimeDx12_141>(new RuntimeDx12_141(p.release()));
}
RecordResult141 RuntimeDx12_141::Record(Controller& controller,const NativeUpscalerGuard& guard,
 const LegacyPermit& permit,const Frame& frame,const Dx12Resources141& resources,bool requested,SrInputContract contract){
 std::lock_guard lock(impl->mutex);
 if(impl->pending||impl->closing||impl->poisoned||!impl->storage.ready)return {RecordStatus141::ContextMismatch,0,std::nullopt};
 auto result=RecordUpscaleDx12_141(controller,guard,permit,frame,impl->storage.binding,resources,
   {impl->api.query,impl->api.dispatch},requested,contract);
 // Failed dispatch can have partially recorded work. It must be discarded too.
 if(result.status==RecordStatus141::Recorded||result.status==RecordStatus141::SdkFailure){
  impl->pending=true;impl->recordSucceeded=result.status==RecordStatus141::Recorded;
 }
 return result;
}
void RuntimeDx12_141::FinishRecording(bool submitted,bool presented){
 std::lock_guard lock(impl->mutex);
 if(!impl->pending)return;
 if(submitted&&!impl->recordSucceeded)impl->poisoned=true;
 impl->storage.binding.forceReset=!(impl->recordSucceeded&&submitted&&presented);
 impl->pending=false;
}
bool RuntimeDx12_141::Close(){
 std::lock_guard lock(impl->mutex);
 if(impl->pending||impl->poisoned||impl->storage.destroyFailed)return false;
 if(!impl->storage.binding.context)return true;
 impl->closing=true;
 if(!impl->signalValue){
  impl->signalValue=1;
  if(FAILED(impl->queue->Signal(impl->fence.Get(),impl->signalValue))){impl->poisoned=true;return false;}
 }
 const auto completed=impl->fence->GetCompletedValue();
 if(completed==(std::numeric_limits<uint64_t>::max)()){impl->poisoned=true;return false;}
 if(completed<impl->signalValue)return false;
 return DestroyRetiredContext141(impl->storage,impl->api)==FFX_API_RETURN_OK;
}
RuntimeDx12_141::~RuntimeDx12_141(){
 // Explicit Close should retire normally. Last-owner destruction never blocks
 // the render/loader thread or frees a context which could still be referenced.
 if(Close())delete impl;
 else {++quarantined;impl=nullptr;} // deliberate process-lifetime quarantine
}
std::uint64_t RuntimeDx12_141::QuarantinedOwners(){return quarantined.load();}
}
