#pragma once
#include <d3d12.h>
#include <wrl/client.h>
#include <array>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <vector>
#include <utility>
#include <framegen/lifecycle/FrameLifecycleDx12.h>

// Caller-owned unsubmitted recordings and independent vendor queues can both
// reference these copies. Time and an application-queue Signal prove neither
// use has ended. The existing owner rings bound ACTIVE allocations. Only the
// unproved RETIRED quarantine is limited to 512 MiB / 64 resources; normal HDR
// or high-resolution active rings are never forced below the selected quality.
namespace GpuCopyRetirement103
{
using Microsoft::WRL::ComPtr;
inline constexpr std::uint64_t MaxBytes=512ull*1024*1024;
inline constexpr std::size_t MaxObjects=64;
struct Snapshot {
    std::uint64_t bytes=0,activeBytes=0,retiredBytes=0,reservedBytes=0;
    std::size_t active=0,retired=0,reserved=0;
    std::uint64_t refusals=0;
    std::uint64_t peakBytes=0,peakRetiredBytes=0,resourcesObserved=0,replacementsPublished=0;
    bool pressure=false;
};
class Book
{
    struct Entry {
        ID3D12Resource* identity=nullptr;
        ComPtr<ID3D12Resource> resource;
        ComPtr<ID3D12Device> device;
        FrameLifecycle::Dx12::RecordingUse103 retirement;
        std::uint64_t bytes=0,reservation=0;
        bool retired=false,blocked=false,recorded=false,observedUses=false;
    };
    struct Pending {std::uint64_t id=0;ID3D12Resource* old=nullptr;std::uint64_t oldBytes=0,newBytes=0;};
    std::vector<Entry> entries;
    std::array<Pending,MaxObjects> pending{};
    std::mutex mutex,collectionMutex;
    std::uint64_t refusals=0,next=1;
    std::uint64_t peakBytes=0,peakRetiredBytes=0,resourcesObserved=0,replacementsPublished=0;
    bool capacityPressure=false;
    Entry* Find(ID3D12Resource* resource)
    {for(auto& e:entries)if(e.identity==resource)return &e;return nullptr;}
    Snapshot Read()
    {
        Snapshot result;result.refusals=refusals;result.pressure=capacityPressure;
        result.peakBytes=peakBytes;result.peakRetiredBytes=peakRetiredBytes;
        result.resourcesObserved=resourcesObserved;result.replacementsPublished=replacementsPublished;
        for(auto& e:entries){result.bytes+=e.bytes;result.pressure|=e.blocked;
            if(e.retired){++result.retired;result.retiredBytes+=e.bytes;}
            else{++result.active;result.activeBytes+=e.bytes;}}
        for(auto& p:pending)if(p.id && p.old){++result.reserved;result.reservedBytes+=p.oldBytes;}
        return result;
    }
    void UpdatePeaks()
    {
        const auto status=Read();
        peakBytes=std::max(peakBytes,status.bytes);
        peakRetiredBytes=std::max(peakRetiredBytes,status.retiredBytes);
    }
    bool Fits(std::uint64_t size)
    {
        const auto status=Read();
        return size && size<=MaxBytes && status.retired+status.reserved<MaxObjects &&
            status.retiredBytes+status.reservedBytes<=MaxBytes-size;
    }
  public:
    void Collect()
    {
        // A probe borrows the book's existing refs. Only this collector may
        // transfer them, so concurrent admission needs no AddRef/Release pair
        // under its outer provider/HUD locks.
        std::unique_lock collectionLock(collectionMutex,std::try_to_lock);
        if(!collectionLock.owns_lock())return;
        struct Probe {
            ID3D12Resource* resource=nullptr;
            ID3D12Device* device=nullptr;
            FrameLifecycle::Dx12::RecordingUse103 retirement;
            bool observedRetired=false,removed=false,complete=false;
        };
        std::vector<Probe> probes;
        {
            std::lock_guard lock(mutex);
            probes.reserve(entries.size());
            for(const auto& entry:entries)
                probes.push_back({entry.identity,entry.device.Get(),entry.retirement,
                    entry.retired && !entry.reservation && entry.observedUses});
        }
        // The use registry may collect COM objects and reenter release hooks.
        // Never call it (or a driver completion query) under the copy-book lock.
        for(auto& probe:probes)
        {
            if(probe.retirement)
                probe.complete=FrameLifecycle::Dx12::Uses().NativeReleasesComplete(probe.retirement);
            else
            {
                probe.removed=probe.device && FAILED(probe.device->GetDeviceRemovedReason());
                probe.complete=probe.observedRetired && FrameLifecycle::Dx12::Uses().CanReuse(probe.resource);
            }
        }
        {
            std::lock_guard lock(mutex);
            for(const auto& probe:probes)
            {
                const auto found=std::find_if(entries.begin(),entries.end(),[&](const Entry& entry){
                    return entry.identity==probe.resource;});
                if(found==entries.end())continue;
                if(probe.retirement)
                {
                    if(probe.complete && found->retirement==probe.retirement)
                    {entries.erase(found);capacityPressure=false;}
                    continue;
                }
                if(found->retirement || (!probe.removed &&
                    !(probe.complete && found->retired && !found->reservation && found->observedUses)))continue;
                std::vector<ComPtr<IUnknown>> objects(2);
                objects[0].Attach(found->resource.Detach());
                objects[1].Attach(found->device.Detach());
                if(!FrameLifecycle::Dx12::Uses().DeferOwnedRelease(objects,found->retirement))
                {
                    found->resource.Attach(static_cast<ID3D12Resource*>(objects[0].Detach()));
                    found->device.Attach(static_cast<ID3D12Device*>(objects[1].Detach()));
                    continue;
                }
                // The worker may reenter any caller lock. Do not wait here and
                // do not return the original quota before native Release ends.
                found->retired=true;found->blocked=false;found->reservation=0;
                UpdatePeaks();
                for(auto& p:pending)if(p.id && p.old==found->identity)p={};
            }
        }
    }
    void ObserveRecording(ID3D12Resource* resource)
    {
        std::lock_guard lock(mutex);
        if(auto* entry=Find(resource)){entry->recorded=true;entry->observedUses=false;}
    }
    bool CanReuse(ID3D12Resource* resource)
    {
        {
            std::lock_guard lock(mutex);
            if(auto* entry=Find(resource);entry &&
               (entry->retired || (entry->recorded && !entry->observedUses)))return false;
        }
        return FrameLifecycle::Dx12::Uses().CanReuse(resource);
    }
    // Only callers that registered every producer recording and SDK exposure
    // may opt into completion collection. Historical untracked copies retain
    // the original dead-device-only quarantine rule.
    void ObserveUses(ID3D12Resource* resource)
    {
        std::lock_guard lock(mutex);
        if(auto* entry=Find(resource))entry->observedUses=true;
    }
    bool Track(ID3D12Resource* resource)
    {
        if(!resource)return false;
        Collect();
        ComPtr<ID3D12Device> device;
        if(FAILED(resource->GetDevice(IID_PPV_ARGS(&device))) || !device)return false;
        const auto desc=resource->GetDesc();
        const auto size=device->GetResourceAllocationInfo(0,1,&desc).SizeInBytes;
        if(!size || size==UINT64_MAX)return false;
        std::lock_guard lock(mutex);
        if(auto* e=Find(resource))return !e->retired;
        if(Read().pressure){++refusals;return false;}
        Entry entry;entry.identity=resource;entry.resource=resource;entry.device=std::move(device);entry.bytes=size;
        entries.push_back(std::move(entry));++resourcesObserved;UpdatePeaks();return true;
    }
    std::uint64_t Reserve(ID3D12Resource* old,ID3D12Device* device,const D3D12_RESOURCE_DESC& desc)
    {
        if(!device)return 0;
        Collect();
        if(old){bool known=false;{std::lock_guard lock(mutex);known=Find(old)!=nullptr;}
            if(!known && !Track(old))return 0;}
        const auto size=device->GetResourceAllocationInfo(0,1,&desc).SizeInBytes;
        if(!size || size==UINT64_MAX)return 0;
        std::lock_guard lock(mutex);
        auto* previous=old?Find(old):nullptr;
        const auto status=Read();
        if(!next || next==UINT64_MAX || (old && (!previous || previous->retired || previous->reservation)) ||
           (status.pressure && (!previous || !previous->blocked)))
        {++refusals;return 0;}
        if((previous && !Fits(previous->bytes)) || (!previous &&
            (status.retired+status.reserved>=MaxObjects || status.retiredBytes+status.reservedBytes>=MaxBytes)))
        {++refusals;if(previous)previous->blocked=true;else capacityPressure=true;return 0;}
        for(auto& p:pending)if(!p.id)
        {
            p={next++,old,previous?previous->bytes:0,size};
            if(previous)previous->reservation=p.id;
            return p.id;
        }
        ++refusals;return 0;
    }
    void Cancel(std::uint64_t token)
    {
        std::lock_guard lock(mutex);
        for(auto& p:pending)if(p.id==token){if(auto* e=Find(p.old);e && e->reservation==token)e->reservation=0;p={};break;}
    }
    bool Publish(std::uint64_t token,ID3D12Resource*& target,ID3D12Resource* replacement)
    {
        if(!replacement)return false;
        ComPtr<ID3D12Device> device;
        if(FAILED(replacement->GetDevice(IID_PPV_ARGS(&device))) || !device)return false;
        const auto desc=replacement->GetDesc();
        const auto size=device->GetResourceAllocationInfo(0,1,&desc).SizeInBytes;
        Entry entry;entry.identity=replacement;entry.resource=replacement;entry.device=std::move(device);entry.bytes=size;
        ID3D12Resource* previous=nullptr;
        {
            std::lock_guard lock(mutex);
            Pending* reservation=nullptr;
            for(auto& p:pending)if(p.id==token){reservation=&p;break;}
            // The actual returned resource supplies its retained device. A
            // wrapping device interface need not have the same pointer value.
            if(!reservation || target!=reservation->old || size!=reservation->newBytes || Find(replacement))return false;
            auto* old=Find(reservation->old);
            if(reservation->old && (!old || old->retired || old->reservation!=token))return false;
            // Allocate vector capacity before committing the old entry's state.
            entries.push_back(std::move(entry));old=Find(reservation->old);
            if(old){old->retired=true;old->blocked=false;old->reservation=0;previous=reservation->old;}
            *reservation={};target=replacement;
            ++resourcesObserved;++replacementsPublished;UpdatePeaks();
        }
        if(previous)previous->Release();
        return true;
    }
    bool Retire(ID3D12Resource*& resource)
    {
        if(!resource)return true;
        bool known=false;{std::lock_guard lock(mutex);known=Find(resource)!=nullptr;}
        if(!known && !Track(resource))return false;
        {
            std::lock_guard lock(mutex);auto* e=Find(resource);
            if(!e || e->reservation)return false;
            if(!e->retired && !Fits(e->bytes)){e->blocked=true;++refusals;return false;}
            e->retired=true;e->blocked=false;
            UpdatePeaks();
        }
        auto* released=resource;resource=nullptr;released->Release();return true;
    }
    Snapshot Status(){std::lock_guard lock(mutex);return Read();}
};
// Static destruction is not GPU completion. The OS owns final process teardown.
inline Book& Copies(){static auto* value=new Book;return *value;}
inline bool ReportAdmission(bool accepted)
{
    if(!accepted){static std::atomic<bool> reported=false;if(!reported.exchange(true))
        LOG_WARN("1.03 GPU copy retirement is pending: keeping old sources and rejecting affected new copies; quarantine limit=512 MiB/64 retired objects. No quality setting changed.");}
    return accepted;
}
class Replacement
{
    Book* book=nullptr;std::uint64_t token=0;
  public:
    Replacement(ID3D12Resource* old,ID3D12Device* device,const D3D12_RESOURCE_DESC& desc,Book& owner=Copies()):book(&owner),token(owner.Reserve(old,device,desc))
    {ReportAdmission(token!=0);}
    ~Replacement(){if(token)book->Cancel(token);}
    Replacement(const Replacement&)=delete;
    explicit operator bool()const{return token!=0;}
    bool Publish(ID3D12Resource*& target,ID3D12Resource* replacement)
    {if(!token || !book->Publish(token,target,replacement))return false;token=0;return true;}
};
inline bool CanReuse(ID3D12Resource* resource){return Copies().CanReuse(resource);}
inline void ObserveRecording(ID3D12Resource* resource){Copies().ObserveRecording(resource);}
inline void ObserveUses(ID3D12Resource* resource){Copies().ObserveUses(resource);}
inline bool Retire(ID3D12Resource*& resource){return ReportAdmission(Copies().Retire(resource));}
inline Snapshot Status(){return Copies().Status();}
}
