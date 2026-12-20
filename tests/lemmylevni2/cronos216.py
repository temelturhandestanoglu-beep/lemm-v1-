"""Exercise production DXGI 10/26 retention on simulated D3D/Vulkan timelines and counted resources."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = (root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp").read_text(encoding="utf-8")


def cut(start, end):
    pos = src.index(start)
    return src[pos:src.index(end, pos)]


assert src.index("s->CheckAlternate(key, g, reserve)") < src.index("s->EnsureFrameNetwork(key, g, colour, why)")
assert "s->RetireGeometry(&g);" in src and "!s->RestoreAlternate(g, colour) && !s->MakeGeometry(g, colour, why)" in src
assert "TakeBuffers().Release(vk.device);\n        FreeBuried(true);" in src
enqueue = cut("    bool Enqueue(ID3D12CommandQueue*", "    void Passthrough(")
assert enqueue.index("TrackProducer(producer)") < enqueue.index("RunNetwork(producer")
assert "queues.list.push_back(failedProducer.queue)" in src and "failedProducer.Release();" in src

cpp = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
using UINT=unsigned;
using UINT64=uint64_t;
using ULONGLONG=UINT64;
using DXGI_FORMAT=UINT;
using VkFormat=UINT;
using VkDevice=int;
constexpr UINT DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R16G16B16A16_FLOAT=10, DXGI_FORMAT_R11G11B10_FLOAT=26;
constexpr UINT VK_FORMAT_UNDEFINED=0, VK_FORMAT_R16G16B16A16_SFLOAT=97, D3D12_TEXTURE_DATA_PITCH_ALIGNMENT=256;
constexpr UINT D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS=4, VK_SUCCESS=0, MZ_NR_JOB_RETIRED=7;
constexpr UINT MZ_NR_JOB_CONSUMER_COMPLETE=5, MZ_NR_JOB_NR_COMPLETE=6, MZ_NR_OK=0;
constexpr UINT MZ_NR_JOB_PRODUCER_SUBMITTED=2, MZ_NR_JOB_PREPARED=1, MZ_NR_INVALID_ARGUMENT=4;
void* JobHandle(uint64_t gen){return reinterpret_cast<void*>(uintptr_t((gen<<1)|1));}
constexpr UINT64 MiB=1ull<<20;
@constants@
ULONGLONG now=123;
ULONGLONG GetTickCount64(){return now;}
namespace nr {void logf(const char*,...) {}}
struct Format { UINT bytes; };
Format MotionFormat(UINT m) { return {m?4u:0u}; }
Format DepthFormat(UINT d) { return {d?4u:0u}; }
Format ColourFormat(UINT c) { return {c==10?8u:4u}; }
struct D3D12_RESOURCE_DESC {
    UINT Dimension=3, Alignment=0;
    UINT64 Width=1708; UINT Height=960, DepthOrArraySize=1, MipLevels=1, Format=10;
    struct {UINT Count=1,Quality=0;} SampleDesc;
    UINT Layout=0,Flags=0;
};
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc;
    D3D12_RESOURCE_DESC GetDesc() const{return desc;}
    unsigned refs=1, id=0, pixel=0, state=0;
    void AddRef(){assert(refs);++refs;}
    void Release(){assert(refs);--refs;}
};
struct Footprint {UINT value=0,d3d=0;};
using D3D12_RESOURCE_STATES=UINT;
constexpr UINT D3D12_RESOURCE_STATE_COMMON=0, D3D12_RESOURCE_STATE_COPY_DEST=1, D3D12_RESOURCE_STATE_COPY_SOURCE=2;
constexpr UINT D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT=1, D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=2;
struct D3D12_TEXTURE_COPY_LOCATION { ID3D12Resource* pResource; UINT type,PlacedFootprint; };
struct D3D12_BOX {UINT left,top,front,right,bottom,back;};
struct ID3D12GraphicsCommandList {
    UINT copies=0;
    void CopyTextureRegion(D3D12_TEXTURE_COPY_LOCATION* dst,int,int,int,D3D12_TEXTURE_COPY_LOCATION* from,
                           const D3D12_BOX* box) {
        assert(from->pResource->state==2 && dst->pResource->state==1);
        assert(box->right==1234 && box->bottom==710 && dst->PlacedFootprint==42);
        ++copies;
        dst->pResource->pixel=from->pResource->pixel;
    }
};
void Transition(ID3D12GraphicsCommandList*, ID3D12Resource* r,UINT old,UINT state){
    assert(r->state==old); r->state=state;
}
@copy@
struct ID3D12CommandQueue { int id; unsigned refs=1; };
struct Producer {
    ID3D12CommandQueue* queue{};
    int id{};
    Producer(int id=0):id(id){}
    static Producer Of(ID3D12CommandQueue* q){ Producer p(q->id); p.queue=q; ++q->refs; return p; }
    void Release(){if(queue){assert(queue->refs>1);--queue->refs;queue=nullptr;}}
};
struct Producers : std::vector<Producer> {
    using std::vector<Producer>::vector;
    bool reject=false;
    void push_back(Producer p){if(reject)throw std::bad_alloc(); std::vector<Producer>::push_back(p);}
};
struct Job {
    bool enqueued=true; UINT state=MZ_NR_JOB_RETIRED;
    ID3D12Resource *colour{}, *motion{}, *depth{};
    UINT motionLeft=0,motionTop=0;
    UINT colourState=9, motionState=0,depthState=0, width=1234,height=710,motionWidth=0,motionHeight=0;
};
struct SharedBuffer {
    ID3D12Resource* resource=nullptr;
    void Release(int){if(resource)resource->Release();resource=nullptr;}
};
using Image=SharedBuffer;
@geometry@
@descriptors@
@buffers@
struct NetworkKey {
    UINT format=VK_FORMAT_R16G16B16A16_SFLOAT;
    bool linear=true;
    UINT model=1;
    bool operator==(const NetworkKey&) const = default;
};
UINT64 observed=0;
int queryError=0;
int vkGetSemaphoreCounterValue(int,int,UINT64* v){*v=observed;return queryError;}
struct Session {
    std::mutex submitMutex, jobMutex;
    Job job;
    bool resetPending=false, gpuUsed=false;
    uint64_t jobGen=1;
    @grave@
    @buried@
    @alternate@
    @planes@
    @bucket@
    bool drsRefusedLogged=false;
    bool fallbackCurrent[2]={};
    bool floatShared=true, infoBuilding=false, prepared=false, failed=false, deviceLost=false;
    struct {UINT64 vramBudgetMb=0;} hooks;
    struct {bool active=false;} geometryHold;
    struct {
        UINT64 used=11500*MiB, budget=16000*MiB;
        bool known=true;
        bool Read(UINT64& u,UINT64& b) const {u=used;b=budget;return known;}
    } vram;
    struct {int device=1;} vk;
    NetworkKey net;
    Producers producers={1};
    Producer lastProducer,failedProducer;
    bool lastProducerListed=false;
    ID3D12CommandQueue* queue=nullptr;
    int fault=0;
    @track@
    bool Enqueue(ID3D12CommandQueue* q,std::string&){
        TrackProducer(q);
        if(fault==2)throw std::runtime_error("network and passthrough failed before Follow");
        output.resource->pixel=input.resource->pixel+(fault==1?0:100);
        return !fault;
    }
    void NoteError(const char*){}
    ~Session(){for(auto& p:producers)p.Release();failedProducer.Release();}
    struct {UINT64 value=0;UINT64 GetCompletedValue() const{return value;}} fence;
    struct To {decltype(Session::fence)* fence;} toVk{&fence};
    struct {int semaphore=0;} fromVk;
    std::atomic<UINT64> lastFinished{3};
    UINT64 producedValue=1;
    int drains=0;
    void Drain(){++drains;FreeBuried(true);}
    @free@
    @retire@
    @size@
    @load@
    @drs@
};
template<typename Fn> int32_t Guard(Session*,Fn fn){try{return fn();}catch(...){return -1;}}
int32_t Fail(int32_t code,const char*){return code;}
void SetError(const char*){}
@inputs@
@enqueue@
@cancel@
@submitted@
constexpr int MZ_NR_FAILED=5;
@queue_retire@
Geometry shape(UINT fmt, UINT w=1708, UINT h=960){
    Geometry g{};
    g.width=g.motionWidth=w;
    g.height=g.motionHeight=h;
    g.colourFormat=fmt;
    g.motionFormat=34;
    if(fmt==26)g.netFormat=VK_FORMAT_R16G16B16A16_SFLOAT;
    return g;
}
const auto a=shape(10), b=shape(26);
ID3D12Resource target(Geometry g){
    ID3D12Resource c;
    c.desc.Width=g.width;
    c.desc.Height=g.height;
    c.desc.Format=g.colourFormat;
    return c;
}
struct Trial {
    Session s;
    std::vector<std::unique_ptr<ID3D12Resource>> resources;
    int allocated=0;
    ID3D12Resource* make(){
        auto p=std::make_unique<ID3D12Resource>();
        p->id=allocated;
        resources.push_back(std::move(p));
        return resources.back().get();
    }
    void create(Geometry g){
        ++allocated;
        auto c=target(g);
        FrameBuffers set;
        set.resultDesc=ResultDesc(&c,g);
        set.geometry=g;
        set.colourFootprint.value=g.colourFormat;
        set.colourFootprint.d3d=42;
        set.result=make();
        set.input.resource=make();
        set.output.resource=make();
        set.colourImage.resource=make();
        set.motionBuffer.resource=make();
        set.motionImage.resource=make();
        if(g.netFormat)set.netImage.resource=make();
        s.UseBuffers(set);
        assert(!set.result && !set.input.resource && !set.colourImage.resource);
    }
    Trial(Geometry g=a){
        observed=0;
        s.submittedGen=s.jobGen;
        s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
        Retire(&s,JobHandle(s.jobGen));
        create(g);
    }
    void retire(Geometry g){
        s.fallbackCurrent[0]=s.fallbackCurrent[1]=true;
        s.RetireGeometry(&g);
        assert(!s.geometry.width && !s.result && !s.fallbackCurrent[0] && !s.fallbackCurrent[1]);
    }
    void finish(){
        s.fence.value=++s.producedValue;
        observed=s.lastFinished++;
        ++s.jobGen;
        s.job.enqueued=true;
        s.submittedGen=s.jobGen;
        s.seedRestoredOutput=false;
        s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
        Retire(&s,JobHandle(s.jobGen));
        s.FreeBuried(false);
        assert(s.buried.empty());
    }
    void change(Geometry g){
        auto colour=target(g);
        s.CheckAlternate(s.net,g,false);
        retire(g);
        if(!s.RestoreAlternate(g,&colour))create(g);
        assert(s.geometry==g && s.result && s.result->refs==1);
        assert(s.colourFootprint.value==g.colourFormat && s.activeResultDesc.Format==g.colourFormat);
        assert(bool(s.netImage.resource)==(g.colourFormat==26));
        for(auto* r:{s.input.resource,s.output.resource,s.motionBuffer.resource,s.motionImage.resource,
                     s.colourImage.resource,s.netImage.resource})
            if(r)assert(r->id==s.result->id && r->refs==1);
        finish();
    }
    ~Trial(){
        s.TakeBuffers().Release(1);
        s.FreeBuried(true);
        s.FreeGraveyard();
        for(auto& r:resources)assert(!r->refs);
    }
};
// Independent simulation. Run many sessions with the same deterministic choices, variable gaps,
// memory pressure, 1708x960 / 1440p / native 4K and the two formats. No frame-time assumptions.
static void StressTransitions() {
    {
        uint32_t seed=0x53084201;
        auto roll=[&](){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;};
        unsigned hits=0, bypassed=0, noBudget=0, native=0, expires=0, resizes=0;
        for(int epoch=0;epoch<500;++epoch) {
            Trial t;
            auto& s=t.s;
            int size=0;
            for(int i=0;i<2000;i++) {
                const unsigned delta[]={0,1,17,33,999,1000,1001,15000,59999,60000,60001};
                unsigned d=delta[roll()%11];
                now+=d;
                bool resize=roll()%23==0;
                if(resize){size=(size+1+roll()%2)%3; ++resizes;}
                unsigned W[]={1708,2560,3840},H[]={960,1440,2160};
                auto g=shape(i%2?10:26,W[size],H[size]);
                s.vram.known=roll()%20!=0;
                s.vram.used=(roll()%10?11500:14800)*MiB;
                bool enough=s.vram.known && s.vram.used==11500*MiB;
                bool had=s.alternate.result!=nullptr;
                bool expected=had && enough && !resize && d<60000 && size!=2;
                if(!enough)++noBudget;
                if(size==2)++native;
                if(had && d>=60000)++expires;
                auto prior=s.alternateHits;
                t.change(g);
                if(expected)++hits;else ++bypassed;
                assert(s.alternateHits==prior+expected);
                assert(!s.drains && s.buried.empty() && s.graveyard.empty());
                assert(s.alternate.result!=s.result);
                if(!enough || size==2 || resize)assert(!s.alternate.result);
            }
        }
        std::printf("PASS 1000000 randomized changes, hits %u, bypass %u, low/unknown budget %u, native 4K %u, expired %u, resize %u, 500 releases\n",hits,bypassed,noBudget,native,expires,resizes);
    }
}

int main() {
    StressTransitions();
    // Real recorded input copy, EnqueueNetwork, Retire and buffer ownership. Simulate both records failing
    // before Follow, a successful passthrough, and a normal network answer, on either producer.
    for(int fault : {0,1,2}) for(int id : {1,2}){
        ID3D12CommandQueue q{id};
        {
            Trial t;
            auto& s=t.s;
            s.output.resource->pixel=777;
            t.change(b);
            t.retire(a);
            auto current=target(a);
            current.pixel=91; current.state=9;
            assert(s.RestoreAlternate(a,&current) && s.seedRestoredOutput && s.output.resource->pixel==777);
            auto record=[&](UINT wantCopies){
                ++s.jobGen;
                s.job=Job{}; s.job.colour=&current;
                s.job.enqueued=false; s.job.state=MZ_NR_JOB_PREPARED;
                ID3D12GraphicsCommandList list;
                assert(RecordInputs(&s,JobHandle(s.jobGen),&list)==0 && list.copies==wantCopies);
                assert(s.input.resource->pixel==current.pixel && !s.input.resource->state);
                assert(current.state==9 && !s.output.resource->state);
                s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
            };
            record(2);
            assert(s.output.resource->pixel==91 && s.seedRestoredOutput);
            const auto previous=s.retiredGen;
            s.fault=fault;
            const auto job=JobHandle(s.jobGen);
            assert(EnqueueNetwork(&s,job,&q)==(fault==2?-1:0));
            assert(s.output.resource->pixel==(fault==0?191u:91u));
            assert(s.producers.size()==size_t(id));
            Retire(&s,JobHandle(previous));
            assert(s.retiredGen==previous && !s.missingProducer);
            Retire(&s,job);
            assert(s.retiredGen==(fault==2?previous:s.jobGen));
            assert(s.seedRestoredOutput==(fault==2) && !s.missingProducer);
            assert(s.resetPending==(fault==2));
            current.pixel=92;
            record(fault==2?2:1);
            if(fault==2)assert(s.output.resource->pixel==92);
        }
        assert(q.refs==1);
    }
    {
        ID3D12CommandQueue q{2};
        {
            Trial t;
            auto& s=t.s;
            s.producers.reject=true;
            try{s.TrackProducer(&q);assert(false);}catch(const std::bad_alloc&){}
            assert(s.failed && s.failedProducer.queue==&q && q.refs==2);
        }
        assert(q.refs==1);
    }
    std::puts("PASS restored copy, two queues, network, fallback, double failure, lost tracking allocation");
    {
        Trial t;
        auto& s=t.s;
        auto* original=s.output.resource;
        auto skip=[&]{
            ++s.jobGen;
            s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
            s.job.enqueued=false;
            Retire(&s,JobHandle(s.jobGen));
            assert(s.missingProducer && s.untrackedProducer);
        };
        skip();
        assert(s.DetachMissingProducer() && !s.geometry.width && s.graveyard.size()==1 && !s.drains);
        observed=s.lastFinished;
        s.FreeBuried(false);
        assert(s.buried.empty() && !s.alternate.result && original->refs==1);
        t.create(a);
        assert(s.output.resource!=original);
        skip();
        assert(!s.DetachMissingProducer() && s.graveyard.size()==1 && !s.drains);
        assert(!s.DetachMissingProducer() && s.graveyard.size()==1 && !s.drains);
        std::puts("PASS missing callback: no reuse, no new wait, bounded quarantine");
    }
    {
        // A failed split leaves an input list that also writes the output on the first restored frame.
        Trial t;
        auto& s=t.s;
        t.change(b);
        t.retire(a);
        auto current=target(a);
        current.pixel=37; current.state=9;
        assert(s.RestoreAlternate(a,&current));
        ++s.jobGen;
        s.job=Job{}; s.job.colour=&current;
        s.job.enqueued=false; s.job.state=MZ_NR_JOB_PREPARED;
        auto* oldOutput=s.output.resource;
        ID3D12GraphicsCommandList list;
        assert(RecordInputs(&s,JobHandle(s.jobGen),&list)==0 && list.copies==2);
        CancelUnsubmitted(&s,JobHandle(s.jobGen));
        assert(s.DetachMissingProducer() && !s.geometry.width && s.graveyard.size()==1 && !s.drains);
        observed=s.lastFinished;
        s.FreeBuried(false);
        // The earlier 26 set still awaits the next producer signal. Neither set can go early.
        assert(s.buried.size()==2 && oldOutput->refs==2);
        s.fence.value=++s.producedValue;
        s.FreeBuried(false);
        assert(s.buried.empty() && oldOutput->refs==1);
        t.create(a);
        s.output.resource->pixel=73;
        oldOutput->pixel=37; // Late execution of the cancelled list.
        assert(s.output.resource->pixel==73 && s.output.resource!=oldOutput);
        std::puts("PASS failed split on restored output: late list cannot overwrite next frame");
    }
    for (bool noMemory : {false,true}) {
        ID3D12CommandQueue extra{2}, unrelated{3};
        {
            Trial t;
            auto& s=t.s;
            s.producers.reject=noMemory;
            ++s.jobGen;
            s.job.state=MZ_NR_JOB_CONSUMER_COMPLETE;
            s.job.enqueued=false;
            const auto job=JobHandle(s.jobGen);
            const auto stale=JobHandle(s.jobGen-1);
            assert(MochizukiNrRetireOnQueue(&s,stale,&unrelated)==0 && unrelated.refs==1);
            assert(MochizukiNrRetireOnQueue(&s,job,&extra)==(noMemory?MZ_NR_FAILED:0));
            assert(s.gpuUsed && s.missingProducer && !s.drains && extra.refs==2);
            assert(MochizukiNrRetireOnQueue(&s,stale,&unrelated)==0 && unrelated.refs==1);
            if (noMemory) assert(s.failed && s.failedProducer.queue==&extra);
            else assert(s.producers.size()==2 && s.producers.back().queue==&extra);
        }
        assert(extra.refs==1 && unrelated.refs==1);
    }
    std::puts("PASS missing callback: real consumer retained for shutdown, including allocation failure");
    // Same-sized, fully submitted float pair, slow scene changes. Session begins on DXGI 10.
    for(bool cache:{false,true}){
        Trial t;
        auto& s=t.s;
        s.vram.known=cache;
        for(int i=0;i<29;++i){
            now+=20000;
            t.change(i%2?a:b);
        }
        assert(t.allocated==(cache?2:30) && s.alternateHits==(cache?28:0) && !s.drains);
        std::printf("29 synthetic changes, budget %s: %d sets allocated, %llu hits, %d drains\n",
                    cache?"known":"unknown",t.allocated,(unsigned long long)s.alternateHits,s.drains);
    }
    {
        Trial t;
        auto& s=t.s;
        for(int i=0;i<100000;++i){
            now+=17;
            t.change(i%2?a:b);
            assert(s.alternate.result && s.alternate.result!=s.result && t.allocated==2);
        }
        assert(s.alternateHits==99999 && !s.drains && t.resources.size()==13);
        std::printf("100000 alternating retirements, sets %d, hits %llu, no drains; estimates %.2f / %.2f MiB\n",
                    t.allocated,(unsigned long long)s.alternateHits,s.FrameBytes(a)/double(MiB),s.FrameBytes(b)/double(MiB));
    }
    {
        Trial t;
        auto& s=t.s;
        t.retire(b);t.create(b);
        for(int i=0;i<7;++i){
            s.fence.value=i==0?1:i==1?UINT64_MAX:2;
            observed=i==2?2:i==3?UINT64_MAX:3;
            s.deviceLost=i==4;
            queryError=i==5;
            if(i==6)s.producers.push_back(2);
            s.FreeBuried(false);
            assert(s.buried.size()==1 && !s.alternate.result);
        }
        s.producers.resize(1);
        s.FreeBuried(false);
        assert(s.buried.empty() && s.alternate.result);
        s.FreeBuried(true);
        assert(!s.alternate.result);
    }
    for(int i=0;i<13;++i){
        Trial t;
        auto& s=t.s;
        if(i==0)s.orphaned=true;
        if(i==1)s.untrackedProducer=s.orphaned=true;
        if(i==2)s.retiredGen=0;
        if(i==3)s.job.enqueued=false;
        if(i==4)s.job.state=0;
        if(i==5)s.producers={1,2};
        if(i==6)s.producers.clear();
        if(i==7)s.infoBuilding=true;
        if(i==8)s.prepared=true;
        if(i==9)s.vram.used=13900*MiB;
        if(i==10)s.hooks.vramBudgetMb=12000;
        if(i==11)s.floatShared=false;
        if(i==12)s.net.linear=false;
        t.change(b);
        assert(!s.alternate.result && s.drains==int(i==5));
        assert(s.graveyard.size()==size_t(i<=1));
    }
    for(int i=0;i<11;++i){
        Trial t;
        auto& s=t.s;
        t.change(b);
        assert(s.alternate.result);
        auto k=s.net;
        if(i==0)++k.model;
        if(i==1)now+=60000;
        if(i==2){s.vram.known=false;now+=1000;}
        if(i==3){s.vram.used=15900*MiB;now+=1000;}
        if(i==4)s.infoBuilding=true;
        if(i==5)s.prepared=true;
        s.CheckAlternate(k,i==6?shape(10,1680):a,i==7);
        if(i>=8){
            t.retire(a);
            auto c=target(a);
            if(i==8)c.desc.Layout=1;
            if(i==9)s.geometryHold.active=true;
            if(i==10)s.vram.known=false;
            assert(!s.RestoreAlternate(a,&c));
        }
        assert(!s.alternate.result);
    }
    {
        Trial t(shape(10,3840,2160));
        t.change(shape(26,3840,2160));
        assert(!t.s.alternate.result);
    }
    // Default auto DRS both with full-size input and with a smaller render subrect.
    for(bool padded:{false,true}){
        Session probe;
        auto drs=[&](UINT fmt){
            auto g=shape(fmt,padded?1708:2560,padded?960:1440);
            auto desc=target(shape(fmt,2560,1440)).desc;
            probe.DrsExtent(1,g.width,g.height,desc,true,g.width,g.height,g.bucketed);
            assert(g.bucketed==padded);
            if(padded){
                g.colourWidth=probe.bucket.limitWidth;
                g.colourHeight=probe.bucket.limitHeight;
            }
            return g;
        };
        Trial t(drs(10));
        for(int i=0;i<29;++i)t.change(drs(i%2?10:26));
        assert(t.allocated==2 && t.s.alternateHits==28);
    }
    {
        Trial t;
        auto& s=t.s;
        assert(s.FloatPair(a,b)&&s.FloatPair(b,a));
        for(int i=0;i<10;++i){
            auto g=b;
            if(i==0)++g.width;
            if(i==1)++g.height;
            if(i==2)++g.motionWidth;
            if(i==3)++g.motionFormat;
            if(i==4)g.bucketed=true;
            if(i==5)g.firstPass=true;
            if(i==6)g.depthFormat=1;
            if(i==7)g.netFormat=0;
            if(i==8)g.colourFormat=28;
            if(i==9)++g.colourWidth;
            assert(!s.FloatPair(a,g));
        }
    }
    std::puts("PASS cronos216: paired lifetimes, timelines, pressure, cancellation, descriptors and eviction");
}
"""
for key, start, end in [
    ("copy", "void CopyToBuffer(", "struct Job\n"),
    ("track", "    void TrackProducer(", "    // Under submitMutex, before the producer's signal."),
    ("inputs", "int32_t RecordInputs(", "// Runs the job's frame once"),
    ("enqueue", "int32_t EnqueueNetwork(", "int32_t RecordOutputs("),
    ("constants", "constexpr UINT64 kFramePixelBytes", "// Held by a network build"),
    ("geometry", "struct Geometry\n{", "// A file's bytes;"),
    ("descriptors", "D3D12_RESOURCE_DESC ResultDesc(", "// The frame's buffers for one geometry"),
    ("buffers", "struct FrameBuffers\n{", "constexpr uint32_t kSlots"),
    ("grave", "    uint64_t retiredGen =", "    // The frame's buffers from before"),
    ("buried", "    struct Buried\n", "    // The next frame's buffers"),
    ("alternate", "    FrameBuffers alternate;", "    uint64_t lastFrameId ="),
    ("planes", "    Geometry geometry;\n    D3D12_RESOURCE_DESC activeResultDesc", "    // Dynamic resolution (DrsExtent)"),
    ("free", "    void FreeGraveyard(", "    void DestroyFences()"),
    ("retire", "    void KeepOrphaned()", "    // The estimated VRAM cost of the network"),
    ("size", "    static UINT64 FrameAllowance(", "    // A network measured:"),
    ("load", "    void UseBuffers(", "    void CreateGeometry("),
    ("bucket", "    struct Bucket\n", "    // Colour and motion formats"),
    ("drs", "    void DrsExtent(", "    // What a frame has put on the queues"),
    ("cancel", "int32_t CancelUnsubmitted(", "int32_t Poll("),
    ("submitted", "int32_t Retire(", "int32_t ResetHistory("),
    ("queue_retire", "int32_t MochizukiNrRetireOnQueue(", 'extern "C" __declspec(dllexport) int32_t MochizukiNrCanKeep('),
]:
    cpp = cpp.replace("@" + key + "@", cut(start, end))


def run_trial(source):
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "cronos"
        subprocess.run(["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                       input=source.encode(), check=True)
        subprocess.run([exe], check=True)


if __name__ == "__main__":
    run_trial(cpp)
