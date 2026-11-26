// Included inside FrameLifecycle::Dx12 after FencePoint. No SDK callback or
// COM Release runs while the registry mutex is held. A completed submission
// does not retire a closed recording that can be submitted again.
struct GpuUseState103
{
    static constexpr std::size_t ObjectCapacity=256,TimelineCapacity=64;
    std::uintptr_t list=0;
    std::uint64_t generation=0,version=0;
    bool logical=false,vendor=false,owner=false,ended=false,issued=false,unknown=false,exposed=false;
    bool retiring=false,releasing=false,retired=false;
    unsigned pending=0;
    std::uint64_t executions=0;
    std::array<ComPtr<IUnknown>,ObjectCapacity> objects{};
    std::size_t objectCount=0;
    std::array<FencePoint,TimelineCapacity> fences{};
    std::size_t fenceCount=0;
    std::array<std::shared_ptr<ComPtr<IUnknown>>,TimelineCapacity> signalUnknown{};
    std::size_t signalUnknownCount=0;
    bool Contains(IUnknown* object)const
    {for(std::size_t i=0;i<objectCount;++i)if(objects[i].Get()==object)return true;return false;}
};
using VendorUse103=std::shared_ptr<GpuUseState103>;
using RecordingUse103=std::shared_ptr<GpuUseState103>;

class GpuUseTracker103
{
  public:
    static constexpr std::size_t Capacity=512;
    struct Recovery
    {
        std::shared_ptr<ComPtr<IUnknown>> queue;
        struct Item {std::shared_ptr<GpuUseState103> state;std::uint64_t version=0;};
        std::array<Item,Capacity> items{};
        std::size_t count=0;
        std::uint64_t afterSequence=0;
    };
    struct Submission
    {
        std::array<std::shared_ptr<GpuUseState103>,Capacity> states{};
        std::size_t count=0;
        std::shared_ptr<ComPtr<IUnknown>> queue;
        Recovery recovery;
        explicit operator bool()const{return count!=0 || recovery.count!=0;}
    };
    using Observer=bool(*)(std::uintptr_t);
  private:
    std::mutex mutex;
    std::array<std::shared_ptr<GpuUseState103>,Capacity> states{};
    std::uint64_t serial=0;
    std::atomic<Observer> observer{nullptr};
    std::condition_variable wake;
    bool stopping=false;
    std::thread worker;

    void ReleaseLoop()
    {
        for(;;)
        {
            std::shared_ptr<GpuUseState103> chosen;
            std::size_t slot=0;
            std::array<ComPtr<IUnknown>,GpuUseState103::ObjectCapacity> release{};
            {
                std::unique_lock lock(mutex);
                wake.wait(lock,[&]{
                    if(stopping)return true;
                    for(const auto& state:states)if(state && state->retiring && !state->releasing)return true;
                    return false;
                });
                for(;slot<states.size();++slot)
                    if(states[slot] && states[slot]->retiring && !states[slot]->releasing)
                    {chosen=states[slot];break;}
                if(!chosen){if(stopping)return;else continue;}
                chosen->releasing=true;
                for(std::size_t i=0;i<chosen->objectCount;++i)release[i]=std::move(chosen->objects[i]);
                chosen->objectCount=0;
            }
            // A Release can reenter resource/HUD callbacks. This thread owns
            // no renderer, provider, HUD, queue-order or registry lock.
            release={};
            {
                std::lock_guard lock(mutex);
                chosen->retired=true;++chosen->version;
                if(states[slot]==chosen)states[slot].reset();
            }
            wake.notify_all();
        }
    }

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
    std::shared_ptr<GpuUseState103>* AvailableSlot()
    {
        for(auto& state:states)if(!state)return &state;
        // Eager proxy registration is metadata, not an in-flight use. Under
        // pressure only a never-used empty registration may be forgotten; a
        // still-observed list can obtain a fresh generation before recording.
        for(auto& state:states)
            if(state && !state->vendor && !state->ended && !state->issued && !state->pending &&
               !state->unknown && !state->retiring && !state->objectCount && !state->fenceCount && !state->signalUnknownCount)
            {
                state->ended=state->retiring=state->retired=true;++state->version;
                state.reset();return &state; // no native reference exists in this empty state
            }
        return nullptr;
    }
  public:
    GpuUseTracker103():worker([this]{ReleaseLoop();}){}
    GpuUseTracker103(const GpuUseTracker103&)=delete;
    ~GpuUseTracker103()
    {
        {std::lock_guard lock(mutex);stopping=true;}
        wake.notify_all();if(worker.joinable())worker.join();
    }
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
        if(auto* slot=AvailableSlot())
        {
            created->list=list;created->generation=++serial;created->logical=logical;
            *slot=std::move(created);return (*slot)->generation;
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
        for(const auto& other:states)if(other && !other->owner && !other->retiring)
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
        for(const auto& state:states)if(state && !state->owner && !state->retiring && state->Contains(canonical.Get()))
        {
            if(orderedList && orderedGeneration && !state->vendor && !state->ended && !state->issued &&
               !state->pending && !state->unknown && !state->signalUnknownCount &&
               state->list==orderedList && state->generation==orderedGeneration)
                continue;
            return false;
        }
        return true;
    }
    Recovery BeforeRecovery(IUnknown* queue)
    {
        Recovery result;
        auto canonical=Canonical(queue);
        if(!canonical)return result;
        result.queue=std::make_shared<ComPtr<IUnknown>>(std::move(canonical));
        std::lock_guard lock(mutex);
        for(const auto& state:states)if(state && !state->pending && !state->unknown)
            for(std::size_t i=0;i<state->signalUnknownCount;++i)
                if(state->signalUnknown[i]->Get()==result.queue->Get())
                {result.items[result.count++]={state,state->version};break;}
        result.afterSequence=TimelineBook::LastIssue();
        return result;
    }
    bool CompleteRecovery(const Recovery& recovery,const FencePoint& point)
    {
        if(!recovery.queue || !point || !point.timeline->privatelyOwned ||
           point.issueSerial<=recovery.afterSequence)return false;
        auto queue=Canonical(point.Queue());
        if(!queue || queue.Get()!=recovery.queue->Get())return false;
        std::array<std::shared_ptr<ComPtr<IUnknown>>,Capacity> release{};
        std::size_t releaseCount=0;
        std::lock_guard lock(mutex);
        for(std::size_t item=0;item<recovery.count;++item)
        {
            const auto& snapshot=recovery.items[item];const auto& state=snapshot.state;
            if(!state || !IsRegistered(state) || state->unknown || state->pending || state->version!=snapshot.version)continue;
            for(std::size_t i=0;i<state->signalUnknownCount;++i)
                if(state->signalUnknown[i]->Get()==recovery.queue->Get())
                {
                    Join(*state,point);
                    release[releaseCount++]=std::move(state->signalUnknown[i]);
                    state->signalUnknown[i]=std::move(state->signalUnknown[--state->signalUnknownCount]);
                    state->signalUnknown[state->signalUnknownCount].reset();
                    ++state->version;break;
                }
        }
        return true;
    }
    bool RecoverQueue(ID3D12CommandQueue* queue)
    {
        const auto recovery=BeforeRecovery(queue);
        if(!recovery.queue)return false;
        if(!recovery.count)return true;
        return CompleteRecovery(recovery,Timelines().Signal(queue));
    }
    template<class IdentityAt> Submission Before(std::size_t count,IdentityAt identityAt,bool logical,IUnknown* queue=nullptr)
    {
        Submission batch;
        batch.recovery=BeforeRecovery(queue);batch.queue=batch.recovery.queue;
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
            if(state->executions==UINT64_MAX)state->unknown=true;else ++state->executions;
            batch.states[batch.count++]=state;
        }
        return batch;
    }
    void Submitted(const Submission& batch,const FencePoint& point)
    {
        // The recovery snapshot predates the new physical Execute/Signal. Its
        // marker can cover already-issued failures, never later or escaped work.
        if(point)CompleteRecovery(batch.recovery,point);
        const auto actualQueue=point?Canonical(point.Queue()):ComPtr<IUnknown>{};
        const bool matchesQueue=!batch.queue || (actualQueue && actualQueue.Get()==batch.queue->Get());
        std::array<std::shared_ptr<ComPtr<IUnknown>>,Capacity> release{};
        std::size_t releaseCount=0;
        std::lock_guard lock(mutex);
        for(std::size_t i=0;i<batch.count;++i)
        {
            const auto& state=batch.states[i];
            if(!state || !IsRegistered(state))continue;
            if(state->pending)--state->pending;else state->unknown=true;
            if(point && matchesQueue)
            {
                Join(*state,point);
                // A new successful marker on this same queue covers older
                // failed markers even if the recording has just replayed.
                if(batch.queue)
                    for(std::size_t j=0;j<state->signalUnknownCount;++j)
                        if(state->signalUnknown[j]->Get()==batch.queue->Get())
                        {
                            release[releaseCount++]=std::move(state->signalUnknown[j]);
                            state->signalUnknown[j]=std::move(state->signalUnknown[--state->signalUnknownCount]);
                            state->signalUnknown[state->signalUnknownCount].reset();break;
                        }
            }
            else if(point)state->unknown=true;
            else if(batch.queue)
            {
                bool present=false;
                for(std::size_t j=0;j<state->signalUnknownCount;++j)
                    if(state->signalUnknown[j]->Get()==batch.queue->Get()){present=true;break;}
                if(!present)
                {
                    if(state->signalUnknownCount==state->signalUnknown.size())state->unknown=true;
                    else state->signalUnknown[state->signalUnknownCount++]=batch.queue;
                }
            }
            else state->unknown=true;
            ++state->version;
        }
    }
    // An exception/failed split may have submitted a prefix. It is never
    // converted to the unsubmitted case by a later Reset or CPU return.
    void Unproven(const Submission& batch)
    {
        std::lock_guard lock(mutex);
        for(std::size_t i=0;i<batch.count;++i)
            if(const auto& state=batch.states[i];state && IsRegistered(state))
            {if(state->pending)--state->pending;state->unknown=true;++state->version;}
    }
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
    RecordingUse103 CaptureRecording(std::uintptr_t list,std::uint64_t generation)
    {
        std::lock_guard lock(mutex);return Find(list,generation);
    }
    bool CompletedExecution(const RecordingUse103& state)
    {
        if(!state)return false;
        std::array<FencePoint,GpuUseState103::TimelineCapacity> points{};
        std::size_t count=0;std::uint64_t version=0;
        {
            std::lock_guard lock(mutex);
            if(state->vendor || !state->ended || !state->issued || state->pending || state->unknown ||
               state->signalUnknownCount || !state->fenceCount)return false;
            count=state->fenceCount;version=state->version;
            for(std::size_t i=0;i<count;++i)points[i]=state->fences[i];
        }
        for(std::size_t i=0;i<count;++i)if(!points[i].Complete())return false;
        std::lock_guard lock(mutex);
        return state->version==version && !state->pending && !state->unknown && !state->signalUnknownCount;
    }
    bool NativeReleasesComplete(const RecordingUse103& state)
    {
        if(!state)return true;
        std::lock_guard lock(mutex);return state->retired;
    }
    std::optional<FencePoint> SingleExecutionPoint(const RecordingUse103& state)
    {
        if(!state)return {};
        std::lock_guard lock(mutex);
        if(state->vendor || !state->issued || state->executions!=1 || state->pending || state->unknown ||
           state->signalUnknownCount || state->fenceCount!=1)return {};
        return state->fences[0];
    }
    // Explicit bounded maintenance/test helper; ordinary admission never waits
    // for native Release or an unrelated owner's mutex.
    bool WaitForRetirement(unsigned milliseconds)
    {
        std::unique_lock lock(mutex);
        return wake.wait_for(lock,std::chrono::milliseconds(milliseconds),[&]{
            for(const auto& state:states)if(state && state->retiring && !state->retired)return false;
            return true;
        });
    }
    // Transfer, never AddRef-then-drop, an owner's already-proved-safe refs.
    // Failure leaves every input reference unchanged. The caller keeps its
    // retired-byte quota until NativeReleasesComplete(token) becomes true.
    bool DeferOwnedRelease(std::vector<ComPtr<IUnknown>>& objects,RecordingUse103& token)
    {
        if(token || objects.empty() || objects.size()>GpuUseState103::ObjectCapacity)return false;
        auto created=std::make_shared<GpuUseState103>();
        created->ended=created->retiring=true;
        {
            std::lock_guard lock(mutex);
            if(serial==UINT64_MAX)return false;
            auto* slot=AvailableSlot();
            if(!slot)return false;
            for(auto& object:objects)if(object)created->objects[created->objectCount++]=std::move(object);
            created->generation=++serial;*slot=created;
        }
        token=std::move(created);
        wake.notify_one();return true;
    }
    // Reserve before native allocation, so destruction never needs a new
    // retirement slot. The book adopts the original ownership reference; the
    // helper keeps a raw alias and sends ReleaseOwner instead of native Release.
    RecordingUse103 ReserveOwner()
    {
        Collect();
        auto created=std::make_shared<GpuUseState103>();created->vendor=created->owner=true;
        std::lock_guard lock(mutex);
        if(serial==UINT64_MAX)return {};
        if(auto* slot=AvailableSlot())
        {created->generation=++serial;*slot=created;return created;}
        return {};
    }
    bool AdoptOwner(const RecordingUse103& reservation,IUnknown* original)
    {
        if(!reservation || !original)return false;
        std::lock_guard lock(mutex);
        if(!IsRegistered(reservation) || !reservation->owner || reservation->ended || reservation->objectCount)return false;
        reservation->objects[0].Attach(original);reservation->objectCount=1;++reservation->version;return true;
    }
    bool CancelOwner(const RecordingUse103& reservation)
    {
        if(!reservation)return false;
        {
            std::lock_guard lock(mutex);
            if(!IsRegistered(reservation) || !reservation->owner || reservation->ended || reservation->objectCount)return false;
            reservation->ended=reservation->retiring=true;++reservation->version;
        }
        wake.notify_one();return true;
    }
    bool ReleaseOwner(IUnknown* original)
    {
        if(!original)return false;
        bool found=false;
        {
            std::lock_guard lock(mutex);
            for(const auto& state:states)
                if(state && state->owner && !state->ended && state->objectCount==1 && state->objects[0].Get()==original)
                {state->ended=state->retiring=true;++state->version;found=true;break;}
        }
        if(found)wake.notify_one();
        return found;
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
        if(auto* slot=AvailableSlot())
        {created->generation=++serial;*slot=created;return created;}
        return {};
    }
    bool MarkVendorExposed(const VendorUse103& use)
    {
        if(!use)return false;
        std::lock_guard lock(mutex);
        if(!use->vendor || use->owner || use->ended || !IsRegistered(use))return false;
        use->exposed=true;++use->version;return true;
    }
    bool CompleteVendor(const VendorUse103& use,ID3D12Fence* fence,std::uint64_t value)
    {
        if(!use || !fence || !value || value==UINT64_MAX)return false;
        auto timeline=std::make_shared<Timeline>();
        timeline->fence=fence;
        {
            std::lock_guard lock(mutex);
            if(!use->vendor || use->owner || use->ended || !IsRegistered(use))return false;
            use->issued=true;use->ended=true;Join(*use,{std::move(timeline),value});++use->version;
        }
        return true;
    }
    bool CancelVendorUnexposed(const VendorUse103& use)
    {
        if(!use)return false;
        {
            std::lock_guard lock(mutex);
            if(!use->vendor || use->owner || use->issued || use->exposed || use->ended || !IsRegistered(use))return false;
            use->ended=true;++use->version;
        }
        Collect();return true;
    }
    bool BindVendorRecording(const VendorUse103& use,std::uintptr_t list,std::uint64_t generation)
    {
        if(!use || !list || !generation)return false;
        {
            std::lock_guard lock(mutex);
            const auto recording=Find(list,generation);
            if(!IsRegistered(use) || !use->vendor || use->owner || use->issued || use->ended ||
               !recording || recording->issued || recording->pending || recording->unknown)return false;
            std::size_t additional=0;
            for(std::size_t i=0;i<use->objectCount;++i)
                if(use->objects[i] && !recording->Contains(use->objects[i].Get()))++additional;
            if(additional>recording->objects.size()-recording->objectCount)return false;
            for(std::size_t i=0;i<use->objectCount;++i)
                if(use->objects[i] && !recording->Contains(use->objects[i].Get()))
                    recording->objects[recording->objectCount++]=std::move(use->objects[i]);
            use->ended=true;++use->version;++recording->version;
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
                if(states[i] && !states[i]->retiring && states[i]->ended && !states[i]->pending &&
                   !states[i]->unknown && !states[i]->signalUnknownCount)
                    candidates[i]=states[i];
        }
        for(std::size_t index=0;index<candidates.size();++index)
        {
            if(!candidates[index])continue;
            Probe probe;
            {
                std::lock_guard lock(mutex);
                const auto& state=states[index];
                if(state!=candidates[index] || state->retiring || !state->ended || state->pending ||
                   state->unknown || state->signalUnknownCount)continue;
                probe.state=state;probe.version=state->version;
                probe.count=state->fenceCount;probe.ready=!state->issued || state->fenceCount!=0;
                for(std::size_t i=0;i<probe.count;++i)probe.fences[i]=state->fences[i];
            }
            for(std::size_t i=0;i<probe.count && probe.ready;++i)probe.ready=probe.fences[i].CanRelease();
            if(!probe.ready)continue;
            bool retired=false;
            {
                std::lock_guard lock(mutex);
                if(states[index]==probe.state && probe.state->version==probe.version)
                {probe.state->retiring=true;++probe.state->version;retired=true;}
            }
            // The slot remains occupied until the worker actually releases
            // these objects, bounding even a native Release that never returns.
            if(retired)wake.notify_one();
        }
    }
};
inline GpuUseTracker103& Uses(){static auto* value=new GpuUseTracker103;return *value;}
