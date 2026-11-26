int main(int argc,char** argv)
{
    assert(argc==2);const std::string mode=argv[1];
    using namespace FrameLifecycle::Dx12;
    ID3D12Device device;ID3D12CommandQueue a(&device),b(&device);
    IUnknown image,heap,other,alias;alias.canonical=&image;
    TimelineBook timelines;GpuUseTracker103 book;
    auto reset=[&](std::uintptr_t list){book.Reset(list);assert(book.WaitForRetirement(1000));};
    auto collect=[&]{book.Collect();assert(book.WaitForRetirement(1000));};
    auto cancel=[&](const VendorUse103& use){const auto ok=book.CancelVendorUnexposed(use);assert(book.WaitForRetirement(1000));return ok;};
    auto gen=book.Open(10);assert(gen);
    auto reserve=[&](std::uintptr_t list,bool logical=false){std::vector<std::uintptr_t> ids{list};
        return book.Before(ids.size(),[&](std::size_t i){return ids[i];},logical);};
    if(mode=="unobserved")
    {
        assert(!book.Generation(99));assert(!book.KeepBatch(99,1,{&image}));assert(image.refs==1);
    }
    else if(mode=="exclusive")
    {
        assert(book.KeepBatch(10,gen,{&image,&heap},{&heap},{&image}));
        assert(!book.KeepBatch(10,gen,{&image,&heap},{&heap},{&image}));
        assert(!book.CanReuse(&heap) && image.refs==2 && heap.refs==2);
        reset(10);assert(image.refs==1 && heap.refs==1);
    }
    else if(mode=="gpu-write")
    {
        assert(book.KeepBatch(10,gen,{&image},{},{&image}));
        assert(book.KeepBatch(10,gen,{&image},{},{&image}));
        auto next=book.Open(11);assert(book.KeepBatch(11,next,{&image}));
        assert(!book.KeepBatch(10,gen,{&image},{},{&image}));
        reset(11);assert(book.CanReuse(&image,10,gen));
    }
    else if(mode=="all-or-none")
    {
        assert(book.KeepBatch(10,gen,{&heap},{&heap}));
        auto next=book.Open(11);assert(!book.KeepBatch(11,next,{&other,&heap},{&heap}));
        assert(other.refs==1 && heap.refs==2);assert(!book.KeepBatch(11,next,{&other},{&image}));
    }
    else if(mode=="canonical")
    {
        assert(book.KeepBatch(10,gen,{&alias},{&alias}));
        assert(!book.CanReuse(&image));assert(image.refs==2 && alias.refs==1);
        auto next=book.Open(11);assert(!book.KeepBatch(11,next,{&image},{},{&image}));
    }
    else if(mode=="replay")
    {
        assert(book.KeepBatch(10,gen,{&image}));
        auto first=reserve(10);auto p1=timelines.Signal(&a);book.Submitted(first,p1);
        p1.Fence()->completed=p1.value;collect();assert(image.refs==2 && !book.CanReuse(&image));
        auto second=reserve(10);auto p2=timelines.Signal(&a);book.Submitted(second,p2);
        auto third=reserve(10);auto p3=timelines.Signal(&b);book.Submitted(third,p3);
        assert(second.count==1 && third.count==1);reset(10);
        p3.Fence()->completed=p3.value;collect();assert(image.refs==2);
        p2.Fence()->completed=p2.value;collect();assert(image.refs==1 && book.CanReuse(&image));
    }
    else if(mode=="reset-during-submit")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto batch=reserve(10);
        reset(10);assert(image.refs==2);
        auto point=timelines.Signal(&a);book.Submitted(batch,point);collect();assert(image.refs==2);
        point.Fence()->completed=point.value;collect();assert(image.refs==1);
    }
    else if(mode=="large-batch")
    {
        assert(book.KeepBatch(10,gen,{&image}));std::vector<std::uintptr_t> ids(1025,99);ids.back()=10;
        auto batch=book.Before(ids.size(),[&](std::size_t i){return ids[i];},false);assert(batch.count==1);
        auto point=timelines.Signal(&b);book.Submitted(batch,point);reset(10);assert(image.refs==2);
        point.Fence()->completed=point.value;collect();assert(image.refs==1);
    }
    else if(mode=="failed-signal")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto batch=reserve(10);book.Unproven(batch);reset(10);
        for(int i=0;i<20;++i)collect();
        assert(image.refs==2 && !book.CanReuse(&image));
    }
    else if(mode=="removed")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto batch=reserve(10);auto point=timelines.Signal(&a);
        book.Submitted(batch,point);reset(10);point.Fence()->completed=UINT64_MAX;collect();assert(image.refs==1);
    }
    else if(mode=="vendor")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto use=book.ReserveVendor({&image});assert(use);
        assert(!book.CanReuse(&image,10,gen));assert(!book.KeepBatch(10,gen,{&image},{},{&image}));
        reset(10);assert(image.refs==2);auto point=timelines.Signal(&b);
        assert(!book.CompleteVendor(use,point.Fence(),0));assert(book.CompleteVendor(use,point.Fence(),point.value));
        use.reset();collect();assert(image.refs==2);point.Fence()->completed=point.value;collect();assert(image.refs==1);
        auto abandoned=book.ReserveVendor({&image});abandoned.reset();collect();assert(!book.CanReuse(&image));
    }
    else if(mode=="vendor-cancel")
    {
        auto use=book.ReserveVendor({&image});assert(use && image.refs==2);
        assert(cancel(use));assert(image.refs==1);assert(!cancel(use));
    }
    else if(mode=="capacity")
    {
        reset(10);std::vector<VendorUse103> hold;
        for(unsigned i=0;i<GpuUseTracker103::Capacity;++i){auto use=book.ReserveVendor({&image});assert(use);hold.push_back(use);}
        assert(!book.ReserveVendor({&image}));assert(image.refs==1+int(GpuUseTracker103::Capacity));
        for(auto& use:hold)assert(cancel(use));
        assert(image.refs==1);
    }
    else if(mode=="reentrant-release")
    {
        assert(book.KeepBatch(10,gen,{&image}));unsigned calls=0;
        image.onRelease=[&]{++calls;assert(book.CanReuse(&other));};reset(10);assert(calls && image.refs==1);image.onRelease={};
    }
    else if(mode=="generation")
    {
        assert(book.KeepBatch(10,gen,{&image}));reset(10);auto next=book.Open(10);assert(next!=gen);
        assert(!book.KeepBatch(10,gen,{&other}));assert(book.KeepBatch(10,next,{&other}));
    }
    else if(mode=="many-replays")
    {
        assert(book.KeepBatch(10,gen,{&image}));FencePoint point;
        for(unsigned i=0;i<2048;++i){auto batch=reserve(10);point=timelines.Signal(&a);book.Submitted(batch,point);point.Fence()->completed=point.value;}
        assert(image.refs==2);reset(10);assert(image.refs==1);
    }
    else if(mode=="executed-timestamp")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto token=book.CaptureRecording(10,gen);assert(token);
        auto batch=reserve(10);auto point=timelines.Signal(&a);book.Submitted(batch,point);
        point.Fence()->completed=point.value;assert(!book.CompletedExecution(token));
        reset(10);assert(book.CompletedExecution(token) && image.refs==1);
        point.Fence()->completed=UINT64_MAX;assert(!book.CompletedExecution(token));
    }
    else if(mode=="unsubmitted-timestamp")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto token=book.CaptureRecording(10,gen);reset(10);
        assert(book.CanReuse(&image) && !book.CompletedExecution(token));
    }
    else if(mode=="vendor-recording")
    {
        auto use=book.ReserveVendor({&image});assert(use);
        assert(!book.BindVendorRecording(use,99,gen));assert(image.refs==2);
        assert(book.BindVendorRecording(use,10,gen));assert(image.refs==2);
        assert(!cancel(use));auto batch=reserve(10);auto point=timelines.Signal(&a);
        book.Submitted(batch,point);point.Fence()->completed=point.value;collect();assert(image.refs==2);
        reset(10);assert(image.refs==1);
    }
    else if(mode=="vendor-exposed")
    {
        auto use=book.ReserveVendor({&image});assert(book.MarkVendorExposed(use));
        assert(!cancel(use));collect();assert(image.refs==2);
        assert(book.BindVendorRecording(use,10,gen));reset(10);assert(image.refs==1);
    }
    else if(mode=="signal-recovery" || mode=="signal-recovery-race" || mode=="escape-not-recovered" || mode=="signal-recovery-reentry")
    {
        assert(book.KeepBatch(10,gen,{&image}));
        {
            auto batch=book.Before(1,[](std::size_t){return std::uintptr_t(10);},false,&a);
            book.Submitted(batch,{});
        }
        if(mode=="escape-not-recovered")book.Escaped(10);
        reset(10);assert(image.refs==2);
        auto recovery=book.BeforeRecovery(&a);auto point=timelines.Signal(&a);
        unsigned released=0;
        if(mode=="signal-recovery-reentry")a.onRelease=[&]{++released;assert(book.CanReuse(&other));};
        if(mode=="signal-recovery-race")book.Escaped(10);
        assert(book.CompleteRecovery(recovery,point));collect();assert(image.refs==2);
        point.Fence()->completed=point.value;collect();
        if(mode=="signal-recovery-race" || mode=="escape-not-recovered")assert(image.refs==2);
        else assert(image.refs==1);
        if(mode=="signal-recovery-reentry")assert(released);
        a.onRelease={};
    }
    else if(mode=="wrong-queue")
    {
        assert(book.KeepBatch(10,gen,{&image}));
        auto batch=book.Before(1,[](std::size_t){return std::uintptr_t(10);},false,&a);
        auto wrong=timelines.Signal(&b);wrong.Fence()->completed=wrong.value;
        book.Submitted(batch,wrong);reset(10);assert(image.refs==2);
    }
    else if(mode=="old-recovery-marker" || mode=="foreign-recovery-marker")
    {
        assert(book.KeepBatch(10,gen,{&image}));
        auto batch=book.Before(1,[](std::size_t){return std::uintptr_t(10);},false,&a);
        book.Submitted(batch,{});reset(10);
        auto old=timelines.Signal(&a);old.Fence()->completed=old.value;
        const auto recovery=book.BeforeRecovery(&a);
        assert(!book.CompleteRecovery(recovery,old));
        auto wrong=timelines.Signal(&b);wrong.Fence()->completed=wrong.value;
        assert(!book.CompleteRecovery(recovery,wrong));collect();assert(image.refs==2);
    }
    else if(mode=="caller-lock-order")
    {
        std::mutex provider,hud;std::condition_variable cv;std::mutex signal;
        bool haveHud=false,enterRelease=false;std::atomic<bool> returned=false;
        assert(book.KeepBatch(10,gen,{&image}));
        image.onRelease=[&]{
            {std::lock_guard lock(signal);enterRelease=true;}cv.notify_all();
            std::lock_guard callback(hud);
        };
        std::unique_lock owner(provider);
        std::thread otherThread([&]{
            std::unique_lock hudOwner(hud);
            {std::lock_guard lock(signal);haveHud=true;}cv.notify_all();
            {std::unique_lock lock(signal);cv.wait(lock,[&]{return enterRelease;});}
            std::lock_guard providerCall(provider);
        });
        {std::unique_lock lock(signal);cv.wait(lock,[&]{return haveHud;});}
        book.Reset(10); // Must return without waiting for the callback's HUD mutex.
        returned=true;owner.unlock();otherThread.join();assert(book.WaitForRetirement(1000));
        assert(returned && image.refs==1);image.onRelease={};
    }
    else if(mode=="owned-transfer")
    {
        ComPtr<IUnknown> held(&image);std::vector<ComPtr<IUnknown>> objects;objects.push_back(std::move(held));
        RecordingUse103 token;assert(book.DeferOwnedRelease(objects,token));assert(!objects[0]);
        assert(book.WaitForRetirement(1000) && book.NativeReleasesComplete(token) && image.refs==1);
        auto original=token;objects[0]=ComPtr<IUnknown>(&image);
        assert(!book.DeferOwnedRelease(objects,token));assert(objects[0] && token==original);
    }
    else if(mode=="owner-reservation")
    {
        auto owner=book.ReserveOwner();assert(owner);assert(book.AdoptOwner(owner,&image));
        assert(image.refs==1 && !book.AdoptOwner(owner,&other));
        assert(!book.CancelOwner(owner) && !book.MarkVendorExposed(owner));
        assert(book.CanReuse(&image));assert(book.KeepBatch(10,gen,{&image},{},{&image}));
        assert(image.refs==2 && !book.CanReuse(&image));
        assert(book.ReleaseOwner(&image) && !book.ReleaseOwner(&image));
        assert(book.WaitForRetirement(1000) && image.refs==1); // recording is still replayable
        reset(10);assert(image.refs==0 && image.released);
    }
    else if(mode=="owner-capacity")
    {
        reset(10);
        std::vector<RecordingUse103> held;
        for(unsigned i=0;i<GpuUseTracker103::Capacity;++i){auto owner=book.ReserveOwner();assert(owner);held.push_back(owner);}
        assert(!book.ReserveOwner());auto returned=held.back();held.pop_back();assert(book.CancelOwner(returned));
        assert(book.WaitForRetirement(1000));assert(book.ReserveOwner()); // exactly one slot recovered
    }
    else if(mode=="empty-recording-pressure")
    {
        for(unsigned i=1;i<GpuUseTracker103::Capacity;++i)assert(book.Open(100+i,true));
        auto owner=book.ReserveOwner();assert(owner && "empty proxy registrations cannot deny all helper allocations");
        assert(book.CancelOwner(owner));assert(book.WaitForRetirement(1000));
    }
    else if(mode=="owner-release-lock")
    {
        auto owner=book.ReserveOwner();assert(book.AdoptOwner(owner,&image));
        std::mutex provider;std::unique_lock lock(provider);std::atomic_bool entered=false;
        image.onRelease=[&]{entered=true;std::lock_guard lock(provider);};
        assert(book.ReleaseOwner(&image)); // final native Release never runs on this locked caller
        lock.unlock();assert(book.WaitForRetirement(1000));assert(entered&&image.refs==0);image.onRelease={};
    }
    else if(mode=="producer-execution")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto token=book.CaptureRecording(10,gen);
        assert(!book.SingleExecutionPoint(token));auto first=reserve(10);assert(!book.SingleExecutionPoint(token));
        auto point=timelines.Signal(&a);book.Submitted(first,point);assert(book.SingleExecutionPoint(token));
        auto replay=reserve(10);assert(!book.SingleExecutionPoint(token));
        book.Submitted(replay,timelines.Signal(&a));assert(!book.SingleExecutionPoint(token));
    }
    else return 2;
    std::puts(("PASS "+mode).c_str());
}
