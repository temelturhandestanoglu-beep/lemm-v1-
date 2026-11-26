#pragma once
#include "FrameBundle.h"
#include <d3d12.h>
#include <wrl/client.h>
#include <misc/GpuFence.h>
#include <misc/DeferredRelease.h>
#include <memory>
#include <vector>

namespace FrameLifecycle::Dx12
{
using Microsoft::WRL::ComPtr;
inline std::uint64_t Qpc()
{
    LARGE_INTEGER value{};
    return QueryPerformanceCounter(&value)?static_cast<std::uint64_t>(value.QuadPart):0;
}
struct Timeline
{
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> fence;
    std::mutex mutex;
    std::uint64_t last=0;
    bool failed=false;
};
struct FencePoint
{
    std::shared_ptr<Timeline> timeline;
    std::uint64_t value=0;
    explicit operator bool()const{return timeline && timeline->fence && value;}
    ID3D12Fence* Fence()const{return timeline?timeline->fence.Get():nullptr;}
    ID3D12CommandQueue* Queue()const{return timeline?timeline->queue.Get():nullptr;}
    GpuFence::State State()const{return *this?GpuFence::Read(Fence(),value):GpuFence::State::Unavailable;}
    std::uint64_t Completed()const{return Fence()?Fence()->GetCompletedValue():0;}
    bool Complete()const{return State()==GpuFence::State::Complete;}
    // Removed is only a dead-device cleanup result, never a reusable slot.
    bool CanRelease()const{const auto s=State();return s==GpuFence::State::Complete || s==GpuFence::State::Removed;}
};
class TimelineBook
{
    std::mutex mutex;
    std::array<std::shared_ptr<Timeline>,64> timelines{};
  public:
    FencePoint Signal(ID3D12CommandQueue* queue)
    {
        if(!queue)return {};
        std::shared_ptr<Timeline> timeline;
        {
            std::lock_guard lock(mutex);
            for(const auto& current:timelines)
                if(current && current->queue.Get()==queue){timeline=current;break;}
            if(!timeline)
            {
                for(auto& slot:timelines)
                {
                    if(slot && slot.use_count()==1)
                    {
                        bool reusable=false;
                        {
                            std::lock_guard timelineLock(slot->mutex);
                            const auto state=GpuFence::Read(slot->fence.Get(),slot->last);
                            reusable=!slot->failed && state==GpuFence::State::Complete;
                        }
                        if(reusable)slot.reset();
                    }
                    if(slot)continue;
                    ComPtr<ID3D12Device> device;
                    if(FAILED(queue->GetDevice(IID_PPV_ARGS(&device))) || !device)return {};
                    auto created=std::make_shared<Timeline>();
                    created->queue=queue; // retain queue identity, including while it is idle
                    if(FAILED(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&created->fence))))return {};
                    slot=timeline=std::move(created);
                    break;
                }
            }
        }
        if(!timeline)return {};
        std::lock_guard lock(timeline->mutex);
        if(timeline->failed || timeline->last>=UINT64_MAX-1 ||
           timeline->fence->GetCompletedValue()==UINT64_MAX)return {};
        const auto value=++timeline->last;
        if(FAILED(queue->Signal(timeline->fence.Get(),value)))
        {
            timeline->failed=true;
            return {}; // no inferred completion after a failed Signal
        }
        return {std::move(timeline),value};
    }
};
inline TimelineBook& Timelines(){static auto* book=new TimelineBook;return *book;}

inline ResourceReceipt Receipt(const FrameIdentity& identity,ID3D12Resource* resource,
                               D3D12_RESOURCE_STATES state,const FencePoint& producer,
                               std::uint64_t generation,std::uint64_t descriptorGeneration,
                               ResourceLifetime lifetime=ResourceLifetime::Owned)
{
    ResourceReceipt result;
    result.identity=identity;
    result.resource=reinterpret_cast<std::uintptr_t>(resource);
    result.producerQueue=reinterpret_cast<std::uintptr_t>(producer.Queue());
    result.completionFence=reinterpret_cast<std::uintptr_t>(producer.Fence());
    result.completionValue=producer.value;
    result.resourceGeneration=generation;
    result.descriptorGeneration=descriptorGeneration;
    result.trackedState=result.expectedState=state;
    result.stateKnown=resource!=nullptr;
    result.submitted=static_cast<bool>(producer);
    result.lifetime=lifetime;
    result.tagQpc=Qpc();
    return result;
}

// The explicit consumer fence covers the SDK/renderer submission, not merely
// its CPU return. An unknown or failed signal retains the references. The
// allocation owner must stop admitting more work after that failure.
class ResourceLease
{
  public:
    static constexpr unsigned Capacity=256;
  private:
    inline static std::atomic<unsigned> active{0};
    struct State
    {
        std::vector<ComPtr<IUnknown>> objects;
        std::vector<FencePoint> producers;
        FencePoint consumer;
        bool sealed=false;
        bool admitted=false;
        State()
        {
            auto count=active.load(std::memory_order_relaxed);
            while(count<Capacity)
                if(active.compare_exchange_weak(count,count+1,std::memory_order_acq_rel))
                {admitted=true;break;}
        }
        ~State(){if(admitted)active.fetch_sub(1,std::memory_order_release);}
        bool Ready()const
        {
            if(!sealed || !consumer || !consumer.CanRelease())return false;
            for(const auto& producer:producers)if(!producer || !producer.CanRelease())return false;
            return true;
        }
    };
    std::shared_ptr<State> state=std::make_shared<State>();
  public:
    ResourceLease()=default;
    ResourceLease(const ResourceLease&)=delete;
    ResourceLease& operator=(const ResourceLease&)=delete;
    ~ResourceLease(){Retire();}
    bool Admitted()const{return state && state->admitted;}
    bool Keep(IUnknown* object)
    {
        if(!object || !Admitted() || state->sealed)return false;
        for(const auto& current:state->objects)if(current.Get()==object)return true;
        if(state->objects.size()>=64)return false;
        state->objects.emplace_back(object);return true;
    }
    void Producer(const FencePoint& point)
    {if(point && !state->sealed)state->producers.push_back(point);}
    bool Seal(const FencePoint& consumer)
    {
        if(!Admitted() || state->sealed)return false;
        state->consumer=consumer;state->sealed=true;
        return static_cast<bool>(consumer);
    }
    bool Sealed()const{return state->sealed;}
    bool Complete()const{return state->Ready();}
    bool Empty()const{return state->objects.empty();}
    void CancelUnsubmitted()
    {if(!state->sealed && state->producers.empty())state->objects.clear();}
    void Retire()
    {
        if(!state || state->objects.empty())return;
        if(state->Ready()){state->objects.clear();return;}
        auto retained=std::move(state);
        // Retain the state separately even if the shutdown collector drops its
        // callbacks. Destruction of an unproved std::function must not Release.
        auto* hold=new std::shared_ptr<State>(std::move(retained));
        DeferredRelease::EnqueueWhen([hold]{return (*hold)->Ready();},[hold]{delete hold;});
        state=std::make_shared<State>();
    }
};

// ONLY_NOW source copies live on the exact observed logical recording. A
// successful Reset discards unsubmitted work, but cannot revoke a queued copy.
// This archive survives list Reset until its frame consumes the receipt.
class RecordingRetention
{
    struct Entry
    {
        std::uintptr_t list=0;
        std::uint64_t generation=0;
        std::unique_ptr<ResourceLease> lease;
        FencePoint producer;
        bool submitted=false, poisoned=false;
    };
    std::array<Entry,256> entries{};
    std::mutex mutex;
    Entry* Find(std::uintptr_t list,std::uint64_t generation)
    {for(auto& e:entries)if(e.list==list && e.generation==generation)return &e;return nullptr;}
  public:
    bool Keep(std::uintptr_t list,std::uint64_t generation,IUnknown* object)
    {
        if(!list || !generation || !object)return false;
        std::lock_guard lock(mutex);
        auto* e=Find(list,generation);
        if(!e)
        {
            for(auto& candidate:entries)
            {
                if(candidate.list)continue;
                candidate.list=list;candidate.generation=generation;
                candidate.lease=std::make_unique<ResourceLease>();
                e=&candidate;break;
            }
        }
        return e && !e->submitted && !e->poisoned && e->lease && e->lease->Keep(object);
    }
    void Submitted(std::uintptr_t list,std::uint64_t generation,const FencePoint& producer)
    {
        std::lock_guard lock(mutex);
        auto* e=Find(list,generation);
        if(!e)return;
        if(e->submitted){e->poisoned=true;return;}
        e->submitted=true;e->producer=producer;e->poisoned=!producer;
        if(e->lease){e->lease->Seal(producer);e->lease.reset();}
    }
    std::optional<FencePoint> Read(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);
        auto* e=Find(list,generation);
        return e && e->submitted && !e->poisoned && e->producer?std::optional(e->producer):std::nullopt;
    }
    void Cancel(std::uintptr_t list)
    {
        std::lock_guard lock(mutex);
        for(auto& e:entries)if(e.list==list && !e.submitted)
        {if(e.lease)e.lease->CancelUnsubmitted();e={};}
    }
    void Forget(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);
        if(auto* e=Find(list,generation);e && e->submitted)*e={};
    }
};
inline RecordingRetention& Recordings(){static auto* value=new RecordingRetention;return *value;}

inline std::uintptr_t Identity(IUnknown* object)
{
    if(!object)return 0;
    ComPtr<IUnknown> canonical;
    return SUCCEEDED(object->QueryInterface(IID_PPV_ARGS(&canonical))) && canonical?
        reinterpret_cast<std::uintptr_t>(canonical.Get()):0;
}
inline std::optional<FrameIdentity> Frame(IUnknown* native,std::uint64_t render,std::uint64_t present=0,std::uint32_t viewport=0)
{return Owners().Frame(Identity(native),render,present,viewport);}
inline bool RegisterOwner(IUnknown* native,std::uintptr_t owner,std::uint32_t provider)
{
    const auto canonical=Identity(native);
    if(!Owners().Claim(canonical,owner,provider))return false;
    return Owners().AddAlias(reinterpret_cast<std::uintptr_t>(native),canonical);
}
class PresentScope
{
    std::uintptr_t native=0,owner=0;
    bool entered=false;
  public:
    PresentScope(IUnknown* source,std::uintptr_t expectedOwner)
        :native(Identity(source)),owner(expectedOwner),entered(Owners().EnterPresent(native,owner)){}
    ~PresentScope(){if(entered)Owners().LeavePresent(native,owner);}
    explicit operator bool()const{return entered;}
    PresentScope(const PresentScope&)=delete;
};
class MaintenanceScope
{
    std::uintptr_t native=0,owner=0;
    bool entered=false;
  public:
    MaintenanceScope(IUnknown* source,std::uintptr_t expectedOwner)
        :native(Identity(source)),owner(expectedOwner),entered(Owners().EnterMaintenance(native,owner)){}
    ~MaintenanceScope(){if(entered)Owners().LeaveMaintenance(native,owner);}
    explicit operator bool()const{return entered;}
    bool Renew(){return entered && Owners().Renew(native,owner);}
    MaintenanceScope(const MaintenanceScope&)=delete;
};
}
