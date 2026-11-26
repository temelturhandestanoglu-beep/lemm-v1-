#pragma once
#include "FrameBundle.h"
#include <d3d12.h>
#include <wrl/client.h>
#include <misc/GpuFence.h>
#include <misc/DeferredRelease.h>
#include <memory>
#include <vector>
#include <condition_variable>
#include <thread>
#include <chrono>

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
    bool privatelyOwned=false;
};
struct FencePoint
{
    std::shared_ptr<Timeline> timeline;
    std::uint64_t value=0;
    std::uint64_t issueSerial=0;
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
    inline static std::atomic<std::uint64_t> issued{0};
    std::mutex mutex;
    std::array<std::shared_ptr<Timeline>,64> timelines{};
  public:
    static std::uint64_t LastIssue(){return issued.load(std::memory_order_acquire);}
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
                    created->privatelyOwned=true;
                    created->queue=queue; // retain queue identity, including while it is idle
                    if(FAILED(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&created->fence))))return {};
                    slot=timeline=std::move(created);
                    break;
                }
            }
        }
        if(!timeline)return {};
        std::lock_guard lock(timeline->mutex);
        if(timeline->last>=UINT64_MAX-1 ||
           timeline->fence->GetCompletedValue()==UINT64_MAX)return {};
        const auto value=++timeline->last;
        auto serial=issued.load(std::memory_order_relaxed);
        do {if(serial==UINT64_MAX)return {};}
        while(!issued.compare_exchange_weak(serial,serial+1,std::memory_order_acq_rel));
        if(FAILED(queue->Signal(timeline->fence.Get(),value)))
        {
            timeline->failed=true;
            return {}; // no inferred completion after a failed Signal
        }
        timeline->failed=false;
        return {std::move(timeline),value,serial+1};
    }
};
inline TimelineBook& Timelines(){static auto* book=new TimelineBook;return *book;}

#include <framegen/lifecycle/GpuUseTracker103.inc>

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
        bool sealed=false,producerUnknown=false;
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
            if(producerUnknown || !sealed || !consumer || !consumer.CanRelease())return false;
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
    {
        if(state->sealed)return;
        if(!point){state->producerUnknown=true;return;}
        for(auto& prior:state->producers)if(prior.timeline==point.timeline)
        {if(point.value>prior.value)prior=point;return;}
        if(state->producers.size()>=64){state->producerUnknown=true;return;}
        state->producers.push_back(point);
    }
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
    {if(!state->sealed && !state->producerUnknown && state->producers.empty())state->objects.clear();}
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
        bool submitted=false, poisoned=false,ended=false,unknown=false;
        unsigned pending=0;
    };
    std::array<Entry,256> entries{};
    std::size_t recycleCursor=0;
    std::mutex mutex;
    Entry* Find(std::uintptr_t list,std::uint64_t generation)
    {for(auto& e:entries)if(e.list==list && e.generation==generation)return &e;return nullptr;}
  public:
    bool Keep(std::uintptr_t list,std::uint64_t generation,IUnknown* object)
    {
        if(!list || !generation || !object)return false;
        std::lock_guard lock(mutex);
        auto* e=Find(list,generation);
        bool created=false;
        if(!e)
        {
            for(auto& candidate:entries)
            {
                if(candidate.list)continue;
                e=&candidate;break;
            }
            if(!e)
            {
                // The frame table has a much smaller, bounded live window. An
                // old completed receipt may be forgotten under pressure; a
                // late consumer then declines the frame rather than inventing
                // a new receipt. Never evict a pending or removed-device copy.
                for(std::size_t n=0;n<entries.size();++n)
                {
                    const auto index=(recycleCursor+n)%entries.size();
                    auto& candidate=entries[index];
                    if(!candidate.ended || candidate.pending || candidate.lease ||
                       !candidate.submitted || !candidate.producer.Complete())continue;
                    candidate={};e=&candidate;recycleCursor=(index+1)%entries.size();break;
                }
            }
            if(e)
            {
                e->list=list;e->generation=generation;
                e->lease=std::make_unique<ResourceLease>();created=true;
            }
        }
        const bool kept=e && !e->ended && !e->pending && !e->submitted && !e->poisoned && e->lease && e->lease->Keep(object);
        // An allocation rejection before any SDK tag must not occupy an empty
        // archive slot forever. Existing recordings still retain prior tags.
        if(!kept && created)*e={};
        return kept;
    }
    void Submitting(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);
        auto* e=Find(list,generation);
        if(!e)return;
        if(e->ended || e->pending==std::numeric_limits<unsigned>::max())
        {e->unknown=e->poisoned=true;return;}
        ++e->pending;
    }
    void Escaped(std::uintptr_t list)
    {
        std::lock_guard lock(mutex);
        for(auto& e:entries)if(e.list==list)e.unknown=e.poisoned=true;
    }
    void Unproven(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);
        if(auto* e=Find(list,generation))
        {if(e->pending)--e->pending;e->unknown=e->poisoned=true;}
    }
    void Submitted(std::uintptr_t list,std::uint64_t generation,const FencePoint& producer)
    {
        std::unique_ptr<ResourceLease> retired;
        FencePoint last;
        {
            std::lock_guard lock(mutex);
            auto* e=Find(list,generation);
            if(!e)return;
            if(e->pending)--e->pending;
            if(e->submitted)e->poisoned=true;
            e->submitted=true;e->producer=producer;
            e->unknown=e->unknown || !producer;e->poisoned=e->poisoned || !producer;
            if(e->lease)e->lease->Producer(producer);
            // A Reset can follow the real Execute before its Signal is observed.
            // The before-submit reservation keeps this exact recording alive.
            if(e->ended && !e->pending)
            {retired=std::move(e->lease);if(!e->unknown)last=e->producer;}
        }
        if(retired)retired->Seal(last);
    }
    std::optional<FencePoint> Read(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);
        auto* e=Find(list,generation);
        return e && e->submitted && !e->poisoned && e->producer?std::optional(e->producer):std::nullopt;
    }
    void Cancel(std::uintptr_t list)
    {
        struct Retirement {std::unique_ptr<ResourceLease> lease;FencePoint last;bool unsubmitted=false;};
        std::vector<Retirement> retired;retired.reserve(entries.size());
        {
            std::lock_guard lock(mutex);
            for(auto& e:entries)if(e.list==list && !e.ended)
            {
                e.ended=true;
                if(e.pending)continue;
                Retirement row;row.lease=std::move(e.lease);
                row.unsubmitted=!e.submitted && !e.unknown;
                if(!e.unknown)row.last=e.producer;
                retired.push_back(std::move(row));
                if(!e.submitted && !e.unknown)e={};
            }
        }
        for(auto& row:retired)if(row.lease)
        {if(row.unsubmitted)row.lease->CancelUnsubmitted();else row.lease->Seal(row.last);}
    }
    void Forget(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);
        if(auto* e=Find(list,generation);e && e->ended && !e->pending && !e->lease)*e={};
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
inline std::optional<OwnerSnapshot> OwnerOf(IUnknown* source)
{
    if(auto known=Owners().Snapshot(reinterpret_cast<std::uintptr_t>(source)))return known;
    return Owners().Snapshot(Identity(source));
}
namespace OwnerScopes
{
enum class Kind { Present, SdkTransaction, Maintenance };
inline Kind PresentKind(PresentRole role)
{return role==PresentRole::SdkTransaction?Kind::SdkTransaction:Kind::Present;}
struct State
{
    std::uintptr_t native=0,owner=0;
    Kind kind=Kind::Present;
    unsigned nativeForward=0,resizeForward=0;
    bool renewed=false;
    State* previous=nullptr;
};
inline thread_local State* current=nullptr;
inline State* Find(std::uintptr_t native,std::uintptr_t owner)
{for(auto* s=current;s;s=s->previous)if(s->native==native && s->owner==owner)return s;return nullptr;}
inline State* Find(std::uintptr_t native,std::uintptr_t owner,Kind kind)
{for(auto* s=current;s;s=s->previous)if(s->native==native && s->owner==owner && s->kind==kind)return s;return nullptr;}
}
// A nested public call is not a continuation merely because it is reentrant.
// Only the exact, same-thread call to the original native entry lends this
// permission; worker threads and foreign swapchains cannot inherit it.
class NativeForwardScope
{
    OwnerScopes::State* state=nullptr;
  public:
    explicit NativeForwardScope(IUnknown* source,bool maintenancePresent=false,
                                PresentRole role=PresentRole::Physical)
    {
        if(const auto owner=OwnerOf(source))
        {
            auto* s=OwnerScopes::Find(owner->native,owner->owner);
            if(s && s->kind==OwnerScopes::Kind::Maintenance)
            {if(maintenancePresent)state=s;}
            else
                state=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::PresentKind(role));
            if(state)++state->nativeForward;
        }
    }
    ~NativeForwardScope(){if(state)--state->nativeForward;}
    NativeForwardScope(const NativeForwardScope&)=delete;
};
class ResizeForwardScope
{
    OwnerScopes::State* state=nullptr;
  public:
    explicit ResizeForwardScope(IUnknown* source)
    {
        if(const auto owner=OwnerOf(source))
            if(auto* s=OwnerScopes::Find(owner->native,owner->owner);s && s->kind==OwnerScopes::Kind::Maintenance)
            {state=s;++state->resizeForward;}
    }
    ~ResizeForwardScope(){if(state)--state->resizeForward;}
    ResizeForwardScope(const ResizeForwardScope&)=delete;
};
class PresentScope
{
    OwnerScopes::State state;
    PresentRole role;
    bool entered=false,owned=false,maintenanceContinuation=false;
  public:
    PresentScope(IUnknown* source,std::uintptr_t expectedOwner,PresentRole admissionRole=PresentRole::Physical)
        : role(admissionRole)
    {
        const auto owner=OwnerOf(source);
        if(!owner || owner->owner!=expectedOwner || owner->retired)return;
        if(const auto* held=OwnerScopes::Find(owner->native,owner->owner))
        {
            if(held->kind==OwnerScopes::Kind::Maintenance)
            {entered=maintenanceContinuation=held->nativeForward!=0;return;}
            if(owner->maintenance || !held->nativeForward)return;
            if(const auto* same=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::PresentKind(role)))
            {entered=same->nativeForward!=0;return;}
            // SDK IUnknown may alias the inner native chain. Even on this
            // thread its physical Present needs a separate exclusive lease.
        }
        if(!Owners().EnterPresent(owner->native,owner->owner,role))return;
        state.native=owner->native;state.owner=owner->owner;state.kind=OwnerScopes::PresentKind(role);
        state.previous=OwnerScopes::current;
        OwnerScopes::current=&state;entered=owned=true;
    }
    ~PresentScope(){if(owned){OwnerScopes::current=state.previous;Owners().LeavePresent(state.native,state.owner,role);}}
    explicit operator bool()const{return entered;}
    bool MaintenanceContinuation()const{return maintenanceContinuation;}
    PresentScope(const PresentScope&)=delete;
};
class MaintenanceScope
{
    OwnerScopes::State state;
    OwnerScopes::State* held=nullptr;
    bool owned=false;
  public:
    MaintenanceScope(IUnknown* source,std::uintptr_t expectedOwner,bool internalResize=false)
    {
        const auto owner=OwnerOf(source);
        if(!owner || owner->owner!=expectedOwner || owner->retired)return;
        if(auto* existing=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::Kind::Maintenance))
        {if(existing->resizeForward)held=existing;return;}
        const auto* physical=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::Kind::Present);
        const auto* sdk=OwnerScopes::Find(owner->native,owner->owner,OwnerScopes::Kind::SdkTransaction);
        const bool allowPhysical=internalResize && physical && physical->nativeForward;
        const bool allowSdk=internalResize && sdk && sdk->nativeForward;
        if((physical && !allowPhysical) || (sdk && !allowSdk))return;
        if(!Owners().EnterMaintenance(owner->native,owner->owner,allowPhysical,allowSdk))return;
        state.native=owner->native;state.owner=owner->owner;state.kind=OwnerScopes::Kind::Maintenance;
        state.previous=OwnerScopes::current;OwnerScopes::current=&state;held=&state;owned=true;
    }
    ~MaintenanceScope(){if(owned){OwnerScopes::current=state.previous;Owners().LeaveMaintenance(state.native,state.owner);}}
    explicit operator bool()const{return held!=nullptr;}
    bool Renew()
    {
        if(!held)return false;
        const auto owner=Owners().Snapshot(held->native);
        if(!owner || owner->owner!=held->owner || owner->retired)return false;
        if(!held->renewed)held->renewed=Owners().Renew(held->native,held->owner);
        return held->renewed;
    }
    MaintenanceScope(const MaintenanceScope&)=delete;
};
}
