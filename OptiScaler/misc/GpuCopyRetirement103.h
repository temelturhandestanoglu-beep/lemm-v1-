#pragma once
#include <d3d12.h>
#include <wrl/client.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <vector>
#include <utility>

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
    bool pressure=false;
};
class Book
{
    struct Entry {
        ComPtr<ID3D12Resource> resource;
        ComPtr<ID3D12Device> device;
        std::uint64_t bytes=0,reservation=0;
        bool retired=false,blocked=false;
    };
    struct Pending {std::uint64_t id=0;ID3D12Resource* old=nullptr;std::uint64_t oldBytes=0,newBytes=0;};
    std::vector<Entry> entries;
    std::array<Pending,MaxObjects> pending{};
    std::mutex mutex;
    std::uint64_t refusals=0,next=1;
    bool capacityPressure=false;
    Entry* Find(ID3D12Resource* resource)
    {for(auto& e:entries)if(e.resource.Get()==resource)return &e;return nullptr;}
    Snapshot Read()
    {
        Snapshot result;result.refusals=refusals;result.pressure=capacityPressure;
        for(auto& e:entries){result.bytes+=e.bytes;result.pressure|=e.blocked;
            if(e.retired){++result.retired;result.retiredBytes+=e.bytes;}
            else{++result.active;result.activeBytes+=e.bytes;}}
        for(auto& p:pending)if(p.id && p.old){++result.reserved;result.reservedBytes+=p.oldBytes;}
        return result;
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
        std::vector<Entry> removed;
        {
            std::lock_guard lock(mutex);
            for(auto i=entries.begin();i!=entries.end();)
                if(i->device && FAILED(i->device->GetDeviceRemovedReason()))
                {
                    for(auto& p:pending)if(p.id && p.old==i->resource.Get())p={};
                    removed.push_back(std::move(*i));i=entries.erase(i);
                }
                else ++i;
            if(!removed.empty())capacityPressure=false;
        } // Release may call hooks; never hold the metadata mutex then.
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
        Entry entry;entry.resource=resource;entry.device=std::move(device);entry.bytes=size;
        entries.push_back(std::move(entry));return true;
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
        Entry entry;entry.resource=replacement;entry.device=std::move(device);entry.bytes=size;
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
inline bool Retire(ID3D12Resource*& resource){return ReportAdmission(Copies().Retire(resource));}
inline Snapshot Status(){return Copies().Status();}
}
