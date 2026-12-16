#pragma once
// Included only by the diagnostic DX12 provider and the WARP test.
// Observe the original return value. Never read shader contents or change
// descriptors, flags, HRESULT, or ownership of any returned object.
#include "spans.h"
#include "HitchMeter.h"
#include <d3d12.h>
#include <type_traits>

namespace LemmyHitch::Spans {
inline void finish(Api api,uint64_t start,uint64_t end,HRESULT hr,void** result) noexcept {
    if(result && end>=start && end-start>=250)
        events.push({start,end,GetCurrentThreadId(),api,SUCCEEDED(hr) && *result!=nullptr});
}

template<class Device,class Desc,Api Kind> struct Timing {
    using Fn=HRESULT (STDMETHODCALLTYPE *)(Device*,const Desc*,REFIID,void**);
    static inline Fn original=nullptr;
#if defined(SPAN_WARP_TEST)
    static inline std::atomic<unsigned> calls{};
#endif
    static HRESULT STDMETHODCALLTYPE call(Device* d,const Desc* args,REFIID iid,void** result) {
#if defined(SPAN_WARP_TEST)
        ++calls;
#endif
        const auto start=Now();
        const auto hr=original(d,args,iid,result);
        finish(Kind,start,Now(),hr,result);
        return hr;
    }
};
using GraphicsCall=Timing<ID3D12Device,D3D12_GRAPHICS_PIPELINE_STATE_DESC,Api::Gfx>;
using ComputeCall=Timing<ID3D12Device,D3D12_COMPUTE_PIPELINE_STATE_DESC,Api::Compute>;
using StreamCall=Timing<ID3D12Device2,D3D12_PIPELINE_STATE_STREAM_DESC,Api::Stream>;
// The SDK C interface offsets are asserted separately in check_device.cpp.
inline void select(ID3D12Device* device) {
    void** methods=*reinterpret_cast<void***>(device);
    GraphicsCall::original=reinterpret_cast<GraphicsCall::Fn>(methods[10]);
    ComputeCall::original=reinterpret_cast<ComputeCall::Fn>(methods[11]);
    ID3D12Device2* v2=nullptr;
    StreamCall::original=nullptr;
    if(SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&v2))) && v2) {
        StreamCall::original=reinterpret_cast<StreamCall::Fn>((*reinterpret_cast<void***>(v2))[47]);
        v2->Release();
    }
}
} // namespace LemmyHitch::Spans

// Keep tracing independent of the application's existing setup transaction.
// An incomplete set must never look like a successful zero-activity sample.
#include <detours/detours.h>
namespace LemmyHitch::Spans {
template<class T> inline bool change(bool enable) {
    auto slot=reinterpret_cast<PVOID*>(&T::original);
    auto code=reinterpret_cast<PVOID>(T::call);
    return (enable?DetourAttach(slot,code):DetourDetach(slot,code))==NO_ERROR;
}
inline bool connect(ID3D12Device* device) {
    const bool enable=device!=nullptr;
    if((generation.load()&1u)==unsigned(enable)) return !enable;
    if(enable) select(device);
    if(!GraphicsCall::original || !ComputeCall::original || !StreamCall::original ||
       DetourTransactionBegin()!=NO_ERROR) return false;
    if(DetourUpdateThread(GetCurrentThread())!=NO_ERROR || !change<GraphicsCall>(enable) ||
       !change<ComputeCall>(enable) || !change<StreamCall>(enable)) {
        DetourTransactionAbort();
        return false;
    }
    if(DetourTransactionCommit()!=NO_ERROR) return false;
    generation.fetch_add(1);
    return true;
}
} // namespace LemmyHitch::Spans
