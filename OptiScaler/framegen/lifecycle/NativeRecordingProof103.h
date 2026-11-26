#pragma once
#include "FrameLifecycleDx12.h"

namespace FrameLifecycle::Dx12
{
// Private data lives on the actual device: no raw-device-address cache and no
// permanent strong reference to a retired device. Publish only after both list
// detours commit and this device's native Execute implementation is observed.
inline constexpr GUID NativeUseProofGuid103={0x2674b696,0xa103,0x4c13,{0x92,0x3a,0x52,0xdb,0x5b,0x8f,0xee,0x17}};
struct NativeUseTargets103 {void* reset=nullptr;void* release=nullptr;};
inline std::atomic<const NativeUseTargets103*> nativeUseTargets103{};

inline bool ObserveNativeRecording103(std::uintptr_t identity)
{
    auto* list=reinterpret_cast<ID3D12GraphicsCommandList*>(identity);
    const auto* targets=nativeUseTargets103.load(std::memory_order_acquire);
    if(!list || !targets || list->GetType()!=D3D12_COMMAND_LIST_TYPE_DIRECT)return false;
    const auto* vtable=*reinterpret_cast<void***>(list);
    if(vtable[10]!=targets->reset || vtable[2]!=targets->release)return false;
    ComPtr<ID3D12Device> device;
    if(FAILED(list->GetDevice(IID_PPV_ARGS(&device))) || !device)return false;
    NativeUseTargets103 proof{};UINT size=sizeof(proof);
    if(FAILED(device->GetPrivateData(NativeUseProofGuid103,&size,&proof)) || size!=sizeof(proof) ||
       proof.reset!=targets->reset || proof.release!=targets->release)return false;
    return Uses().Open(identity,false)!=0;
}
inline bool BindNativeRecordingDevice103(ID3D12Device* device,bool executeObserved)
{
    const auto* targets=nativeUseTargets103.load(std::memory_order_acquire);
    if(!device || !executeObserved || !targets)return false;
    if(FAILED(device->SetPrivateData(NativeUseProofGuid103,sizeof(*targets),targets)))return false;
    Uses().SetObserver(ObserveNativeRecording103);return true;
}
// The same actual Reset may traverse a wrapper and the early native hook.
// Suppress only an observation of that same object, not a different nested list.
struct NativeResetObservation103
{
    inline static thread_local NativeResetObservation103* active=nullptr;
    NativeResetObservation103* previous=active;
    std::uintptr_t identity;
    bool forwarded=false;
    explicit NativeResetObservation103(ID3D12GraphicsCommandList* list)
        :identity(reinterpret_cast<std::uintptr_t>(list))
    {
        for(auto* call=previous;call;call=call->previous)
            if(call->identity==identity){forwarded=true;break;}
        active=this;
    }
    ~NativeResetObservation103(){active=previous;}
    void Complete(HRESULT result)
    {if(SUCCEEDED(result) && !forwarded)Uses().Reset(identity);}
};
}
