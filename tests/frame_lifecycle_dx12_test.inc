int main()
{
    using namespace FrameLifecycle;
    using namespace FrameLifecycle::Dx12;
    ID3D12Device device;
    ID3D12CommandQueue a(&device),b(&device);
    TimelineBook timelines;
    auto pa=timelines.Signal(&a),pb=timelines.Signal(&b);
    assert(pa && pb && pa.Fence()!=pb.Fence());
    pb.Fence()->completed=pb.value;
    assert(pb.Complete() && !pa.Complete());
    assert(a.refs>1 && b.refs>1); // retained COM identity prevents pointer alias
    auto later=timelines.Signal(&a);
    assert(later.value==pa.value+1 && later.Fence()==pa.Fence());
    pa.Fence()->completed=pa.value;
    assert(pa.Complete() && !later.Complete());
    ID3D12Resource texture;
    {
        ResourceLease lease;
        assert(lease.Admitted());
        assert(lease.Keep(&texture));
        lease.Producer(pa);
        assert(lease.Seal(later));
        assert(!lease.Keep(&texture));
    }
    assert(texture.refs==2 && !texture.released);
    DeferredRelease::Collect();
    assert(texture.refs==2); // producer completion alone never releases consumer use
    later.Fence()->completed=later.value;
    DeferredRelease::Collect();
    assert(texture.refs==1);
    {
        ResourceLease neverSubmitted;
        assert(neverSubmitted.Keep(&texture));
        neverSubmitted.CancelUnsubmitted();
        assert(texture.refs==1);
    }
    RecordingRetention copies;
    ID3D12Resource copied;
    assert(copies.Keep(100,1,&copied));
    assert(copied.refs==2);
    copies.Cancel(100); // observed successful native Reset before submission
    assert(copied.refs==1);
    assert(copies.Keep(100,2,&copied));
    auto copyPoint=timelines.Signal(&b);
    copies.Submitted(100,2,copyPoint);
    copyPoint.Fence()->completed=copyPoint.value;
    DeferredRelease::Collect();
    assert(copied.refs==2 && "first completion cannot retire a replayable command list");
    copies.Cancel(100); // Reset after Execute cannot revoke a queued copy
    assert(copies.Read(100,2) && copied.refs==1); // Reset plus actual completion now permits release
    assert(!copies.Read(100,3));
    copyPoint.Fence()->completed=copyPoint.value;
    DeferredRelease::Collect();
    assert(copied.refs==1);
    assert(copies.Read(100,2));
    copies.Forget(100,2);
    assert(!copies.Read(100,2));
    assert(copies.Keep(101,1,&copied));
    copies.Submitted(101,1,copyPoint);
    copies.Submitted(101,1,copyPoint);
    assert(!copies.Read(101,1)); // ambiguous multiple execution is not exact input
    copies.Cancel(101);
    DeferredRelease::Collect();
    {
        // An endless stream of distinct, completed recordings must not consume
        // the bounded receipt archive forever. Pending copies stay addressable.
        RecordingRetention archive;
        ID3D12Resource waiting,completed;
        auto waitingPoint=timelines.Signal(&a);
        assert(archive.Keep(900,1,&waiting));
        archive.Submitted(900,1,waitingPoint);
        for(unsigned i=0;i<320;++i)
        {
            assert(archive.Keep(1000+i,1,&completed) && "completed receipt archive must recycle metadata");
            auto done=timelines.Signal(&b);
            archive.Submitted(1000+i,1,done);
            done.Fence()->completed=done.value;
            archive.Cancel(1000+i); // closed recordings remain replayable until Reset/release
            DeferredRelease::Collect();
            assert(archive.Read(1000+i,1));
            assert(archive.Read(900,1) && waiting.refs==2);
            assert(completed.refs==1);
        }
        waitingPoint.Fence()->completed=waitingPoint.value;
        archive.Cancel(900);
        DeferredRelease::Collect();
        assert(waiting.refs==1);
    }
    a.fail=true;
    assert(!timelines.Signal(&a));
    assert(!timelines.Signal(&a)); // cannot re-open an uncertain timeline
    ID3D12Resource unknown;
    {
        ResourceLease lease;
        assert(lease.Keep(&unknown));
        assert(!lease.Seal({}));
    }
    DeferredRelease::Collect();
    assert(unknown.refs==2); // no age- or Present-count based release
    pb.Fence()->completed=UINT64_MAX;
    assert(!pb.Complete() && pb.CanRelease());
    auto receipt=Receipt({1,2,3,4,0},&texture,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,pb,4,4);
    assert(Validate(receipt.identity,receipt,{reinterpret_cast<uintptr_t>(&b),pb.Completed(),4,4,false})==Rejection::DeviceRemoved);
    std::vector<std::unique_ptr<ResourceLease>> pressure;
    for(unsigned i=0;i<ResourceLease::Capacity;++i)pressure.push_back(std::make_unique<ResourceLease>());
    ResourceLease denied;
    assert(!denied.Admitted() && !denied.Keep(&texture));
    assert(texture.refs==1);
    std::puts("PASS native fence timelines, COM retention, producer/consumer retirement, failure quarantine and bounded admission (CPU interface fixture)");
}
