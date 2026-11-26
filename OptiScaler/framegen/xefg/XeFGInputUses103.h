#pragma once
#include "XeFGFrameAdmission.h"
#include <framegen/lifecycle/FrameLifecycleDx12.h>

namespace xefg
{
// The pinned XeFG contract has two different consumers: ONLY_NOW records its
// copy in the supplied list; UNTIL_NEXT_PRESENT uses the initialization queue
// at the matching native Present. A producer-list fence cannot replace either.
class InputUses103
{
  public:
    struct Key
    {
        std::uintptr_t context=0,owner=0;
        std::uint64_t generation=0;
        FrameKey frame{};
        bool operator==(const Key&)const=default;
        explicit operator bool()const{return context && owner && generation && frame.epoch && frame.sourceSerial;}
    };
    struct Entry
    {
        Key key{};
        FrameLifecycle::Dx12::VendorUse103 use;
        // The vendor lease retains this exact initialization queue as well as
        // the tagged texture; later SetCommandQueue calls cannot change it.
        ID3D12CommandQueue* queue=nullptr;
        bool accepted=false,presented=false;
    };
    using Token=std::shared_ptr<Entry>;
    static constexpr std::size_t Capacity=128;
  private:
    std::mutex mutex;
    std::array<Token,Capacity> entries{};
  public:
    Token Reserve(const Key& key,ID3D12Resource* resource,ID3D12CommandQueue* queue)
    {
        if(!key || !resource || !queue)return {};
        auto token=std::make_shared<Entry>();
        token->key=key;token->queue=queue;
        token->use=FrameLifecycle::Dx12::Uses().ReserveVendor({resource,queue});
        if(!token->use)return {};
        {
            std::lock_guard lock(mutex);
            for(auto& entry:entries)if(!entry){entry=token;return token;}
        }
        FrameLifecycle::Dx12::Uses().CancelVendorUnexposed(token->use);
        return {};
    }
    bool Expose(const Token& token)
    {return token && FrameLifecycle::Dx12::Uses().MarkVendorExposed(token->use);}
    void Accepted(const Token& token)
    {
        if(!token)return;
        std::lock_guard lock(mutex);
        for(const auto& entry:entries)if(entry==token){entry->accepted=true;break;}
    }
    void CancelUnexposed(const Token& token)
    {
        if(!token || !FrameLifecycle::Dx12::Uses().CancelVendorUnexposed(token->use))return;
        Token release;
        {
            std::lock_guard lock(mutex);
            for(auto& entry:entries)if(entry==token){release=std::move(entry);break;}
        }
    }
    void Presented(const Key& key)
    {
        if(!key)return;
        std::array<Token,Capacity> pending{};
        std::size_t count=0;
        {
            std::lock_guard lock(mutex);
            for(const auto& entry:entries)
            {
                if(!entry || !entry->accepted)continue;
                if(entry->key==key)entry->presented=true;
                // A later successful Present can retry a failed Signal only
                // for sources whose actual Present already returned success.
                if(entry->presented && entry->key.context==key.context && entry->key.owner==key.owner &&
                   entry->key.generation==key.generation && entry->key.frame.epoch==key.frame.epoch)
                    pending[count++]=entry;
            }
        }
        std::array<Token,Capacity> release{};
        std::size_t releaseCount=0;
        for(std::size_t i=0;i<count;++i)
        {
            const auto& token=pending[i];
            const auto point=FrameLifecycle::Dx12::Timelines().Signal(token->queue);
            if(!point || !FrameLifecycle::Dx12::Uses().CompleteVendor(token->use,point.Fence(),point.value))continue;
            std::lock_guard lock(mutex);
            for(auto& entry:entries)if(entry==token){release[releaseCount++]=std::move(entry);break;}
        }
        // Native resource Release is performed by the bounded use-ledger worker.
        // Entry and fence-owner destruction is outside this metadata mutex.
    }
};
}
