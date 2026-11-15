#pragma once
#include "sdk_dispatch141.hpp"
#include <d3d12.h>

namespace lemmylevni::legacy {
struct Dx12View141 {
    ID3D12Resource* resource=nullptr;
    // Actual state established by the calling renderer's barriers. D3D12 has
    // no GetCurrentState API; this value must never be guessed from a format.
    D3D12_RESOURCE_STATES state=D3D12_RESOURCE_STATE_COMMON;
};
struct Dx12Resources141 {
    ID3D12GraphicsCommandList* commandList=nullptr;
    ID3D12CommandQueue* queue=nullptr;
    Dx12View141 color{},depth{},motion{},output{};
};
// Validates actual resource dimensions, formats, device and command-list type.
// Caller keeps these borrowed COM objects alive until submitted GPU work ends,
// supplies verified producer waits and performs all state transitions. No queue
// execution, fence signaling, presentation or context destruction happens here.
RecordResult141 RecordUpscaleDx12_141(Controller&,const NativeUpscalerGuard&,const LegacyPermit&,
    const Frame&,const SdkContext141&,const Dx12Resources141&,const SdkApi141&,bool requested,
    SrInputContract contract=SrInputContract::EngineMetadata);
}
