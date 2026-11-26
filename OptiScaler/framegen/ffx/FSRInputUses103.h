#pragma once
#include <framegen/lifecycle/FrameLifecycleDx12.h>

// The pinned public FSR provider stores Configure's HUDLessColor/distortion
// pointers, then records their reads on DispatchCallback's commandList. The
// adapter serializes Configure, callback dispatch and successful context destroy
// with its SDK-operation guard. A successful overwrite can close an UNBOUND
// exposure: no SDK Dispatch using those pointers has been entered. A bound
// exposure belongs only to the actual callback recording, never an app marker.
class FSRInputUses103
{
  public:
    struct Key
    {
        std::uintptr_t context=0,owner=0;
        std::uint64_t generation=0,frame=0;
        bool operator==(const Key&)const=default;
        explicit operator bool()const{return context && owner && generation;}
        bool SameContext(const Key& other)const
        {return context==other.context && owner==other.owner && generation==other.generation;}
    };
    struct Entry
    {
        Key key{};
        FrameLifecycle::Dx12::VendorUse103 use;
        ID3D12CommandQueue* queue=nullptr; // retained by use
        bool bound=false,closed=false,retiring=false;
    };
    using Token=std::shared_ptr<Entry>;
    static constexpr std::size_t Capacity=64;
  private:
    std::mutex mutex;
    std::array<Token,Capacity> entries{};

    void Prune()
    {
        FrameLifecycle::Dx12::Uses().Collect();
        std::array<Token,Capacity> snapshot{},release{};
        {std::lock_guard lock(mutex);snapshot=entries;}
        for(std::size_t i=0;i<snapshot.size();++i)
        {
            if(!snapshot[i] || !FrameLifecycle::Dx12::Uses().NativeReleasesComplete(snapshot[i]->use))continue;
            std::lock_guard lock(mutex);
            if(entries[i]==snapshot[i])release[i]=std::move(entries[i]);
        }
    }
    void RetryClosed()
    {
        std::array<Token,Capacity> pending{};
        std::size_t count=0;
        {
            std::lock_guard lock(mutex);
            for(const auto& token:entries)
                if(token && token->closed && !token->bound && !token->retiring)
                    pending[count++]=token;
        }
        for(std::size_t i=0;i<count;++i)
        {
            const auto& token=pending[i];
            const auto point=FrameLifecycle::Dx12::Timelines().Signal(token->queue);
            if(!point || !FrameLifecycle::Dx12::Uses().CompleteVendor(token->use,point.Fence(),point.value))continue;
            std::lock_guard lock(mutex);token->retiring=true;
        }
        Prune();
    }
    void CloseUnbound(const Key& key,const Token& except={})
    {
        {
            std::lock_guard lock(mutex);
            for(const auto& token:entries)
                if(token && token!=except && token->key.SameContext(key) && !token->bound && !token->retiring)
                    token->closed=true;
        }
        // Successful context closure/overwrite remains a proof after a failed
        // marker. A later admission can retry that exact held queue even after
        // the context generation has advanced.
        RetryClosed();
    }
  public:
    Token Reserve(const Key& key,std::vector<IUnknown*> resources,ID3D12CommandQueue* queue)
    {
        if(!key || !queue)return {};
        RetryClosed();
        resources.push_back(queue);
        auto token=std::make_shared<Entry>();
        token->key=key;token->queue=queue;
        token->use=FrameLifecycle::Dx12::Uses().ReserveVendor(resources);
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
    void CancelUnexposed(const Token& token)
    {
        if(token)FrameLifecycle::Dx12::Uses().CancelVendorUnexposed(token->use);
        Prune();
    }
    void Configured(const Token& token)
    {if(token)CloseUnbound(token->key,token);}
    bool Bind(const Token& token,std::uintptr_t list)
    {
        if(!token || !list)return false;
        {
            std::lock_guard lock(mutex);
            if(token->bound || token->closed || token->retiring)return false;
        }
        const auto generation=FrameLifecycle::Dx12::Uses().Generation(list);
        if(!FrameLifecycle::Dx12::Uses().BindVendorRecording(token->use,list,generation))return false;
        std::lock_guard lock(mutex);token->bound=true;
        return true;
    }
    void Overwritten(const Key& key){if(key)CloseUnbound(key);}
    void ContextDestroyed(const Key& key,bool success){if(success && key)CloseUnbound(key);}
};
