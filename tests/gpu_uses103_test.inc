int main(int argc,char** argv)
{
    assert(argc==2);const std::string mode=argv[1];
    using namespace FrameLifecycle::Dx12;
    ID3D12Device device;ID3D12CommandQueue a(&device),b(&device);
    IUnknown image,heap,other,alias;alias.canonical=&image;
    TimelineBook timelines;GpuUseTracker103 book;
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
        book.Reset(10);assert(image.refs==1 && heap.refs==1);
    }
    else if(mode=="gpu-write")
    {
        assert(book.KeepBatch(10,gen,{&image},{},{&image}));
        assert(book.KeepBatch(10,gen,{&image},{},{&image}));
        auto next=book.Open(11);assert(book.KeepBatch(11,next,{&image}));
        assert(!book.KeepBatch(10,gen,{&image},{},{&image}));
        book.Reset(11);assert(book.CanReuse(&image,10,gen));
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
        p1.Fence()->completed=p1.value;book.Collect();assert(image.refs==2 && !book.CanReuse(&image));
        auto second=reserve(10);auto p2=timelines.Signal(&a);book.Submitted(second,p2);
        auto third=reserve(10);auto p3=timelines.Signal(&b);book.Submitted(third,p3);
        assert(second.count==1 && third.count==1);book.Reset(10);
        p3.Fence()->completed=p3.value;book.Collect();assert(image.refs==2);
        p2.Fence()->completed=p2.value;book.Collect();assert(image.refs==1 && book.CanReuse(&image));
    }
    else if(mode=="reset-during-submit")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto batch=reserve(10);
        book.Reset(10);assert(image.refs==2);
        auto point=timelines.Signal(&a);book.Submitted(batch,point);book.Collect();assert(image.refs==2);
        point.Fence()->completed=point.value;book.Collect();assert(image.refs==1);
    }
    else if(mode=="large-batch")
    {
        assert(book.KeepBatch(10,gen,{&image}));std::vector<std::uintptr_t> ids(1025,99);ids.back()=10;
        auto batch=book.Before(ids.size(),[&](std::size_t i){return ids[i];},false);assert(batch.count==1);
        auto point=timelines.Signal(&b);book.Submitted(batch,point);book.Reset(10);assert(image.refs==2);
        point.Fence()->completed=point.value;book.Collect();assert(image.refs==1);
    }
    else if(mode=="failed-signal")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto batch=reserve(10);book.Unproven(batch);book.Reset(10);
        for(int i=0;i<20;++i)book.Collect();
        assert(image.refs==2 && !book.CanReuse(&image));
    }
    else if(mode=="removed")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto batch=reserve(10);auto point=timelines.Signal(&a);
        book.Submitted(batch,point);book.Reset(10);point.Fence()->completed=UINT64_MAX;book.Collect();assert(image.refs==1);
    }
    else if(mode=="vendor")
    {
        assert(book.KeepBatch(10,gen,{&image}));auto use=book.ReserveVendor({&image});assert(use);
        assert(!book.CanReuse(&image,10,gen));assert(!book.KeepBatch(10,gen,{&image},{},{&image}));
        book.Reset(10);assert(image.refs==2);auto point=timelines.Signal(&b);
        assert(!book.CompleteVendor(use,point.Fence(),0));assert(book.CompleteVendor(use,point.Fence(),point.value));
        use.reset();book.Collect();assert(image.refs==2);point.Fence()->completed=point.value;book.Collect();assert(image.refs==1);
        auto abandoned=book.ReserveVendor({&image});abandoned.reset();book.Collect();assert(!book.CanReuse(&image));
    }
    else if(mode=="vendor-cancel")
    {
        auto use=book.ReserveVendor({&image});assert(use && image.refs==2);
        assert(book.CancelVendorUnexposed(use));assert(image.refs==1);assert(!book.CancelVendorUnexposed(use));
    }
    else if(mode=="capacity")
    {
        book.Reset(10);std::vector<VendorUse103> hold;
        for(unsigned i=0;i<GpuUseTracker103::Capacity;++i){auto use=book.ReserveVendor({&image});assert(use);hold.push_back(use);}
        assert(!book.ReserveVendor({&image}));assert(image.refs==1+int(GpuUseTracker103::Capacity));
        for(auto& use:hold)assert(book.CancelVendorUnexposed(use));
        assert(image.refs==1);
    }
    else if(mode=="reentrant-release")
    {
        assert(book.KeepBatch(10,gen,{&image}));unsigned calls=0;
        image.onRelease=[&]{++calls;assert(book.CanReuse(&other));};book.Reset(10);assert(calls && image.refs==1);image.onRelease={};
    }
    else if(mode=="generation")
    {
        assert(book.KeepBatch(10,gen,{&image}));book.Reset(10);auto next=book.Open(10);assert(next!=gen);
        assert(!book.KeepBatch(10,gen,{&other}));assert(book.KeepBatch(10,next,{&other}));
    }
    else if(mode=="many-replays")
    {
        assert(book.KeepBatch(10,gen,{&image}));FencePoint point;
        for(unsigned i=0;i<2048;++i){auto batch=reserve(10);point=timelines.Signal(&a);book.Submitted(batch,point);point.Fence()->completed=point.value;}
        assert(image.refs==2);book.Reset(10);assert(image.refs==1);
    }
    else return 2;
    std::puts(("PASS "+mode).c_str());
}
