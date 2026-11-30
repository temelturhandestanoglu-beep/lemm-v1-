#pragma once
#include "LegacyGuideSafety.h"
#include <d3d12.h>
#include <wrl/client.h>

// The Context covers this list with its normal frame signal as well. Only this
// list's own signal can expose its two cut words while the flow tail is pending.
namespace AmdPresentExperimental {
class F5CutPrefix {
    Microsoft::WRL::ComPtr<ID3D12CommandAllocator> allocator_;
    Microsoft::WRL::ComPtr<ID3D12GraphicsCommandList> list_;
    Microsoft::WRL::ComPtr<ID3D12Fence> fence_;
    LegacyGuideSafety::FrameStamp frame_{};
    ID3D12CommandQueue* queue_=nullptr;
    HANDLE event_=nullptr;
    std::uint64_t registered_=0;
    bool open_=false,signaled_=false;
    std::uint64_t ready_=0,late_=0;
public:
    ~F5CutPrefix(){if(event_)CloseHandle(event_);}
    ID3D12GraphicsCommandList* Begin(ID3D12Device* device) {
        if(open_){if(FAILED(list_->Close()))return nullptr;open_=false;}
        if(signaled_) {
            const auto completed=fence_->GetCompletedValue();
            if(completed==UINT64_MAX || completed<frame_.serial)return nullptr;
        }
        frame_={};queue_=nullptr;signaled_=false;
        if(!fence_ && FAILED(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence_))))return nullptr;
        if(!allocator_ && FAILED(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&allocator_))))return nullptr;
        if(!list_) {
            if(FAILED(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator_.Get(),nullptr,IID_PPV_ARGS(&list_))))return nullptr;
        }else if(FAILED(allocator_->Reset()) || FAILED(list_->Reset(allocator_.Get(),nullptr)))return nullptr;
        open_=true;return list_.Get();
    }
    HRESULT Close() {
        if(!open_)return E_FAIL;
        open_=false;return list_->Close();
    }
    HRESULT Submit(ID3D12CommandQueue* queue,const LegacyGuideSafety::FrameStamp& frame) {
        if(!queue || open_ || !list_ || !LegacyGuideSafety::Valid(frame))return E_FAIL;
        frame_=frame;queue_=queue;
        ID3D12CommandList* work[]={list_.Get()};
        queue->ExecuteCommandLists(1,work);
        const auto hr=queue->Signal(fence_.Get(),frame.serial);
        signaled_=SUCCEEDED(hr);return hr;
    }
    template<class Remaining> LegacyGuideSafety::Completion Observe(ID3D12CommandQueue* queue,const LegacyGuideSafety::FrameStamp& frame,Remaining remaining) {
        if(!signaled_ || queue!=queue_ || !LegacyGuideSafety::SameFrame(frame_,frame))return {};
        LegacyGuideSafety::Completion observation{reinterpret_cast<std::uintptr_t>(fence_.Get()),fence_->GetCompletedValue()};
        if(observation.value==UINT64_MAX || observation.Reached(frame.serial))return observation;
        if(!remaining())return observation;
        if(!event_)event_=CreateEventW(nullptr,TRUE,FALSE,nullptr);
        if(!event_)return observation;
        // Keep outstanding registrations alive after timeout. Reuse only after both
        // the previous signal and its event notification have actually arrived.
        if(registered_) {
            if(observation.value<registered_ || WaitForSingleObject(event_,0)!=WAIT_OBJECT_0)return observation;
            registered_=0;
        }
        if(!ResetEvent(event_) || FAILED(fence_->SetEventOnCompletion(frame.serial,event_)))return observation;
        registered_=frame.serial;
        const auto grant=remaining();
        if(grant) {
            WaitForSingleObject(event_,grant);
            observation.value=fence_->GetCompletedValue();
        }
        return observation;
    }
    bool Count(bool ready) {
        if(ready_+late_==600)ready_=late_=0;
        if(ready)++ready_;else ++late_;
        return ready_+late_==600;
    }
    std::uint64_t ReadyCount()const{return ready_;}
    std::uint64_t LateCount()const{return late_;}
};
}
