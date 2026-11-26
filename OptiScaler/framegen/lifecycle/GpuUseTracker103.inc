// Included inside FrameLifecycle::Dx12 after FencePoint. No SDK callback or
// COM Release runs while the registry mutex is held. A completed submission
// does not retire a closed recording that can be submitted again.
struct GpuUseState103
{
    static constexpr std::size_t ObjectCapacity=256,TimelineCapacity=64;
    std::uintptr_t list=0;
    std::uint64_t generation=0,version=0;
    bool logical=false,vendor=false,ended=false,issued=false,unknown=false;
    unsigned pending=0;
    std::array<ComPtr<IUnknown>,ObjectCapacity> objects{};
    std::size_t objectCount=0;
    std::array<FencePoint,TimelineCapacity> fences{};
    std::size_t fenceCount=0;
    bool Contains(IUnknown* object)const
    {for(std::size_t i=0;i<objectCount;++i)if(objects[i].Get()==object)return true;return false;}
};
using VendorUse103=std::shared_ptr<GpuUseState103>;

class GpuUseTracker103
{
  public:
    static constexpr std::size_t Capacity=512;
    struct Submission
    {
        std::array<std::shared_ptr<GpuUseState103>,Capacity> states{};
        std::size_t count=0;
        explicit operator bool()const{return count!=0;}
    };
    using Observer=bool(*)(std::uintptr_t);
  private:
    std::mutex mutex;
    std::array<std::shared_ptr<GpuUseState103>,Capacity> states{};
    std::uint64_t serial=0;
    std::atomic<Observer> observer{nullptr};

    std::shared_ptr<GpuUseState103> Find(std::uintptr_t list,std::uint64_t generation=0)
    {
        for(const auto& state:states)
            if(state && !state->vendor && !state->ended && state->list==list &&
               (!generation || state->generation==generation))return state;
        return {};
    }
    static ComPtr<IUnknown> Canonical(IUnknown* object)
    {
        ComPtr<IUnknown> result;
        if(object && FAILED(object->QueryInterface(IID_PPV_ARGS(&result))))return {};
        return result;
    }
    static bool CanonicalBatch(const std::vector<IUnknown*>& input,std::vector<ComPtr<IUnknown>>& output)
    {
        if(input.size()>GpuUseState103::ObjectCapacity)return false;
        output.reserve(input.size());
        for(auto* object:input)
        {
            if(!object)continue;
            auto held=Canonical(object);
            if(!held)return false;
            bool present=false;
            for(const auto& old:output)if(old.Get()==held.Get()){present=true;break;}
            if(!present)output.push_back(std::move(held));
        }
        return true;
    }
    static bool Contains(const std::vector<ComPtr<IUnknown>>& objects,IUnknown* object)
    {for(const auto& held:objects)if(held.Get()==object)return true;return false;}
    static void Join(GpuUseState103& state,const FencePoint& point)
    {
        if(!point){state.unknown=true;return;}
        for(std::size_t i=0;i<state.fenceCount;++i)
            if(state.fences[i].timeline==point.timeline)
            {
                if(point.value>state.fences[i].value)state.fences[i]=point;
                return;
            }
        if(state.fenceCount==state.fences.size()){state.unknown=true;return;}
        state.fences[state.fenceCount++]=point;
    }
    bool IsRegistered(const std::shared_ptr<GpuUseState103>& target)const
    {for(const auto& state:states)if(state==target)return true;return false;}
  public:
    void SetObserver(Observer value){observer.store(value,std::memory_order_release);}
    // Called only for a proxy whose full lifecycle we own, or a native list
    // whose Reset/Release and compatible native queue implementation are hooked.
    std::uint64_t Open(std::uintptr_t list,bool logical=false)
    {
        if(!list)return 0;
        Collect();
        auto created=std::make_shared<GpuUseState103>();
        std::lock_guard lock(mutex);
        if(const auto existing=Find(list))return existing->generation;
        if(serial==UINT64_MAX)return 0;
        for(auto& slot:states)if(!slot)
        {
            created->list=list;created->generation=++serial;created->logical=logical;
            slot=std::move(created);return slot->generation;
        }
        return 0;
    }
    std::uint64_t Generation(std::uintptr_t list)
    {
        if(!list)return 0;
        Collect();
        {
            std::lock_guard lock(mutex);
            if(const auto state=Find(list))return state->unknown?0:state->generation;
        }
        const auto observe=observer.load(std::memory_order_acquire);
        if(!observe || !observe(list))return 0;
        std::lock_guard lock(mutex);
        const auto state=Find(list);
        return state && !state->unknown?state->generation:0;
    }
    bool KeepBatch(std::uintptr_t list,std::uint64_t generation,const std::vector<IUnknown*>& input,
                   const std::vector<IUnknown*>& cpuExclusive={},const std::vector<IUnknown*>& gpuWrites={})
    {
        if(!list || !generation)return false;
        std::vector<ComPtr<IUnknown>> objects,cpu,gpu;
        if(!CanonicalBatch(input,objects) || objects.empty() || !CanonicalBatch(cpuExclusive,cpu) ||
           !CanonicalBatch(gpuWrites,gpu))return false;
        for(const auto& object:cpu)if(!Contains(objects,object.Get()))return false;
        for(const auto& object:gpu)if(!Contains(objects,object.Get()))return false;
        Collect();
        std::lock_guard lock(mutex);
        const auto state=Find(list,generation);
        if(!state || state->issued || state->pending || state->unknown)return false;
        std::size_t additional=0;
        for(const auto& object:objects)if(!state->Contains(object.Get()))++additional;
        if(additional>state->objects.size()-state->objectCount)return false;
        for(const auto& other:states)if(other)
        {
            // CPU descriptor/upload writes are not ordered by command-list
            // position. Even an earlier use in this same recording forbids one.
            for(const auto& object:cpu)if(other->Contains(object.Get()))return false;
            if(other==state)continue;
            for(const auto& object:gpu)if(other->Contains(object.Get()))return false;
        }
        for(auto& object:objects)if(!state->Contains(object.Get()))
            state->objects[state->objectCount++]=std::move(object);
        ++state->version;
        return true;
    }
    bool CanReuse(IUnknown* object,std::uintptr_t orderedList=0,std::uint64_t orderedGeneration=0)
    {
        auto canonical=Canonical(object);
        if(!canonical)return false;
        Collect();
        std::lock_guard lock(mutex);
        for(const auto& state:states)if(state && state->Contains(canonical.Get()))
        {
            if(orderedList && orderedGeneration && !state->vendor && !state->ended && !state->issued &&
               !state->pending && !state->unknown && state->list==orderedList && state->generation==orderedGeneration)
                continue;
            return false;
        }
        return true;
    }
    template<class IdentityAt> Submission Before(std::size_t count,IdentityAt identityAt,bool logical)
    {
        Submission batch;
        std::lock_guard lock(mutex);
        // Scan the tracked set, not a bounded prefix of the game's batch.
        // Every batch size and every compatible queue type is covered.
        for(const auto& state:states)
        {
            if(!state || state->vendor || state->ended || state->logical!=logical || !state->objectCount)continue;
            bool found=false;
            for(std::size_t i=0;i<count;++i)if(identityAt(i)==state->list){found=true;break;}
            if(!found)continue;
            if(state->pending==std::numeric_limits<unsigned>::max()){state->unknown=true;continue;}
            ++state->pending;state->issued=true;++state->version;
            batch.states[batch.count++]=state;
        }
        return batch;
    }
    void Submitted(const Submission& batch,const FencePoint& point)
    {
        std::lock_guard lock(mutex);
        for(std::size_t i=0;i<batch.count;++i)
        {
            const auto& state=batch.states[i];
            if(!state || !IsRegistered(state))continue;
            if(state->pending)--state->pending;else state->unknown=true;
            Join(*state,point);++state->version;
        }
    }
    // An exception/failed split may have submitted a prefix. It is never
    // converted to the unsubmitted case by a later Reset or CPU return.
    void Unproven(const Submission& batch){Submitted(batch,{});}
    void Reset(std::uintptr_t list)
    {
        {
            std::lock_guard lock(mutex);
            for(const auto& state:states)if(state && !state->vendor && !state->ended && state->list==list)
            {state->ended=true;++state->version;}
        }
        Collect();
    }
    void Released(std::uintptr_t list){Reset(list);}
    void Escaped(std::uintptr_t list)
    {
        std::lock_guard lock(mutex);
        for(const auto& state:states)if(state && !state->vendor && state->list==list)
        {state->unknown=true;++state->version;}
    }
    VendorUse103 ReserveVendor(const std::vector<IUnknown*>& input)
    {
        std::vector<ComPtr<IUnknown>> objects;
        if(!CanonicalBatch(input,objects) || objects.empty())return {};
        Collect();
        auto created=std::make_shared<GpuUseState103>();
        created->vendor=true;
        for(auto& object:objects)created->objects[created->objectCount++]=std::move(object);
        std::lock_guard lock(mutex);
        if(serial==UINT64_MAX)return {};
        for(auto& slot:states)if(!slot)
        {created->generation=++serial;slot=created;return created;}
        return {};
    }
    bool CompleteVendor(const VendorUse103& use,ID3D12Fence* fence,std::uint64_t value)
    {
        if(!use || !fence || !value || value==UINT64_MAX)return false;
        auto timeline=std::make_shared<Timeline>();
        timeline->fence=fence;
        {
            std::lock_guard lock(mutex);
            if(!use->vendor || use->ended || !IsRegistered(use))return false;
            use->issued=true;use->ended=true;Join(*use,{std::move(timeline),value});++use->version;
        }
        return true;
    }
    bool CancelVendorUnexposed(const VendorUse103& use)
    {
        if(!use)return false;
        {
            std::lock_guard lock(mutex);
            if(!use->vendor || use->issued || use->ended || !IsRegistered(use))return false;
            use->ended=true;++use->version;
        }
        Collect();return true;
    }
    void Collect()
    {
        struct Probe
        {
            std::shared_ptr<GpuUseState103> state;
            std::uint64_t version=0;
            std::array<FencePoint,GpuUseState103::TimelineCapacity> fences{};
            std::size_t count=0;
            bool ready=false;
        };
        // Snapshot candidates with one lock; active/replayable and empty slots
        // do not each take a hot-path lock. Fence reads and COM releases remain
        // outside the registry mutex.
        std::array<std::shared_ptr<GpuUseState103>,Capacity> candidates{};
        {
            std::lock_guard lock(mutex);
            for(std::size_t i=0;i<states.size();++i)
                if(states[i] && states[i]->ended && !states[i]->pending && !states[i]->unknown)
                    candidates[i]=states[i];
        }
        for(std::size_t index=0;index<candidates.size();++index)
        {
            if(!candidates[index])continue;
            Probe probe;
            {
                std::lock_guard lock(mutex);
                const auto& state=states[index];
                if(state!=candidates[index] || !state->ended || state->pending || state->unknown)continue;
                probe.state=state;probe.version=state->version;
                probe.count=state->fenceCount;probe.ready=!state->issued || state->fenceCount!=0;
                for(std::size_t i=0;i<probe.count;++i)probe.fences[i]=state->fences[i];
            }
            for(std::size_t i=0;i<probe.count && probe.ready;++i)probe.ready=probe.fences[i].CanRelease();
            if(!probe.ready)continue;
            std::shared_ptr<GpuUseState103> retired;
            {
                std::lock_guard lock(mutex);
                if(states[index]==probe.state && probe.state->version==probe.version)
                    retired=std::move(states[index]);
            }
            // Dropping a registry slot does not leave references in a caller's
            // VendorUse/Submission handle. Move the retained COM objects out
            // while serialized, then Release them outside the mutex.
            if(retired)
            {
                std::array<ComPtr<IUnknown>,GpuUseState103::ObjectCapacity> release{};
                {
                    std::lock_guard lock(mutex);
                    for(std::size_t i=0;i<retired->objectCount;++i)release[i]=std::move(retired->objects[i]);
                    retired->objectCount=0;
                }
            }
        }
    }
};
inline GpuUseTracker103& Uses(){static auto* value=new GpuUseTracker103;return *value;}
