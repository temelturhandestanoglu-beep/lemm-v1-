"""Check first-use pixel freshness on the large 10/26 pairs when the override is absent.

Use the production retention, recording and cancellation methods with the existing mock
D3D/Vulkan timelines. The single sentinel pixel and the synthetic network represent
resource ownership and copy order only. WARP handles the rendering comparisons.
"""
from cronos216 import cpp, run_trial

source = cpp[:cpp.index("// Independent simulation.")] + r"""
Geometry padded(unsigned fmt) {
    Geometry g=shape(fmt,2560,1440);
    g.bucketed=true;
    g.colourWidth=g.motionWidth=3840;
    g.colourHeight=g.motionHeight=2160;
    return g;
}
int main() {
    assert(unsetenv("LEMMY_217_ADAPTIVE_VRAM")==0);
    unsigned checked=0, cancelled=0;
    for(unsigned fmt:{10u,26u}) for(int mode:{0,1,2,3}) for(int n=0;n<1000;++n){
        ID3D12CommandQueue q{1+n%2};
        {
            const auto first=padded(fmt),second=padded(fmt==10?26:10);
            Trial t(first);
            auto& s=t.s;
            assert(s.floatCache.adaptive);
            t.change(second);
            t.change(first);
            auto* stale=s.output.resource;
            stale->pixel=0xfedcba98u;
            t.change(second);
            assert(s.alternate.output.resource==stale && s.floatCache.residentBytes>200*MiB);
            t.retire(first);
            auto current=target(first);
            current.pixel=1701u+unsigned(n);
            current.state=9;
            assert(s.RestoreAlternate(first,&current));
            assert(s.seedRestoredOutput && s.output.resource==stale && s.output.resource->pixel!=current.pixel);
            const auto job=JobHandle(++s.jobGen);
            s.job=Job{};
            s.job.colour=&current;
            s.job.enqueued=false;
            s.job.state=MZ_NR_JOB_PREPARED;
            ID3D12GraphicsCommandList list;
            assert(RecordInputs(&s,job,&list)==0 && list.copies==2);
            assert(s.input.resource->pixel==current.pixel && stale->pixel==current.pixel);
            assert(!s.output.resource->state && !s.input.resource->state && current.state==9);
            if(mode==3){
                CancelUnsubmitted(&s,job);
                assert(s.DetachMissingProducer() && !s.geometry.width && !s.drains);
                observed=s.lastFinished;
                s.FreeBuried(false);
                assert(s.buried.size()==2 && stale->refs==2);
                s.fence.value=++s.producedValue;
                s.FreeBuried(false);
                assert(s.buried.empty() && stale->refs==1);
                t.create(first);
                s.output.resource->pixel=77;
                stale->pixel=94;
                assert(s.output.resource->pixel==77 && s.output.resource!=stale);
                ++cancelled;
            }else{
                s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
                s.fault=mode;
                assert(EnqueueNetwork(&s,job,&q)==(mode==2?-1:0));
                assert(s.output.resource->pixel==current.pixel+(mode==0?100:0));
                Retire(&s,job);
                assert(s.seedRestoredOutput==(mode==2));
            }
            assert(!s.drains);
            ++checked;
        }
        assert(q.refs==1);
    }
    std::printf("PASS automatic large sets: %u seeded restores across two formats, %u delayed cancellations isolated\n",
                checked,cancelled);
}
"""
run_trial(source)
