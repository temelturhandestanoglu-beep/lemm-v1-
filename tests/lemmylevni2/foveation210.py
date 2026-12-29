"""AC4's three working grids. Run the actual decision code with a controlled async builder and VRAM query."""
from pathlib import Path
import os, subprocess, tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler' / 'dlssnr'
runtime = (root / 'backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text(encoding='utf-8')
present = (root / 'amd/PresentExperimental.h').read_text(encoding='utf-8')
backend = (root / 'backend/MochizukiBackend.cpp').read_text(encoding='utf-8')
assert 'mochizuki->HoldPresentGrid(' in present, '2.1.9 switches the working extent before the network is ready'
assert 'MochizukiNrHoldPresentGrid' in backend and 'MochizukiNrHoldPresentGrid' in runtime
assert 's->EnsureFrameNetwork(key, g, colour, why)' in runtime
assert present.index('mochizuki->HoldPresentGrid(') < present.index('const bool gridChanged') < present.index('foveation->Warp(')
assert ('if (modified)\n            Compose(back, backState, result, !foveated && result == runtimeAnswer, resultState);'
        in present)
# 2.1.14: the result's state for the BGRA8 draw: NON_PIXEL_SHADER_RESOURCE unless the image guard replaced it.
assert present.count('D3D12_RESOURCE_STATES resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;') == 1
assert ('if (result != nrAnswer)\n                    resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |\n'
        '                                  D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;') in present
# 2.1.14: a foveated frame's unwarped answer is never copied as the runtime's own (ComposeCopies).
assert present.index('ID3D12Resource* const runtimeAnswer = result;') < present.index('result = foveation->Unwarp(')

def extract(start, end, source=runtime):
    i = source.index(start)
    return source[i:source.index(end, i)]

assert 'MochizukiNrHoldGridFrame' in backend and 'MochizukiNrHoldGridFrame' in runtime
assert 'if (!frame.grid.passes)' in backend and 'frame.grid.jitter' in backend and 'frame.grid.temporal' in backend
assert present.index('fresh->PrepareGrid(') < present.index('const bool gridChanged')
logic = extract('    static NetworkKey RenoKey(', '    // The build for buildKey, on the builder thread')
assert 'Drain(' not in logic and 'wait_for(' not in logic and 'std::try_to_lock' in logic
src = r"""
#include <algorithm>
#include <cstdlib>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <span>
#include "MochizukiNrApi.h"
#include <mutex>
#include <string>
#include <utility>
using UINT = unsigned;
using UINT64 = uint64_t;
constexpr UINT64 kVramMarginBytes = 64ull<<20;
constexpr UINT DXGI_FORMAT_R32G32_FLOAT=16, DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R8G8B8A8_UNORM=28, DXGI_FORMAT_R16G16_FLOAT=34;
using DXGI_FORMAT=unsigned;
constexpr UINT DXGI_FORMAT_B8G8R8A8_UNORM=87;
struct Format{UINT vk;};
Format ColourFormat(UINT f){assert(f==28 || f==87);return {f==28?37u:44u};}
using VkFormat=unsigned;
using ULONGLONG=UINT64;
constexpr VkFormat VK_FORMAT_UNDEFINED=0;
bool IsLinear(UINT){return false;}
@BUCKET_CONSTANTS@
@KEY@
@GEOMETRY@
struct Desc { UINT Width=2560,Height=1440,Format=28,Layout=0; bool operator==(const Desc&) const=default; };
using D3D12_RESOURCE_DESC=Desc;
struct ID3D12Resource { UINT tag=0; Desc desc; Desc GetDesc(){return desc;} };
Desc ResultDesc(ID3D12Resource* r,const Geometry& g){return {g.width,g.height,g.colourFormat,r->GetDesc().Layout};}
bool SameDesc(Desc a,Desc b){return a==b;}
struct FrameBuffers {Geometry geometry;Desc resultDesc;void Release(int){}};
namespace nr { void logf(const char*,...){} }
namespace nr::renodx {
 struct Settings {UINT source_encoding=0; float linear_unit_nits=0; UINT passes=1; float resolution_scale=1; bool follow_input_res=false;};
 UINT stack_passes(const Settings& s){return s.passes;}
 void working_resolution(const Settings&,UINT w,UINT h,UINT,UINT,UINT* outW,UINT* outH){*outW=w;*outH=h;}
}
struct NrError {enum Kind {Invalid,OutOfMemory,DeviceLost};NrError(Kind,const char*){}};
UINT64 tick=1;
UINT64 GetTickCount64(){return tick;}
@DELAYS@
@HOLD@
struct Gate {
 bool blocked=false,locked=false;
 bool try_lock(){if(blocked || locked)return false;return locked=true;}
 void lock(){assert(!locked && !blocked); locked=true;}
 void unlock(){assert(locked);locked=false;}
};
struct Session {
 Hold<NetworkKey> buildHold,gridRetry;
 @BUCKET@
 bool drsRefusedLogged=false;
 @DRS@
 void applyDrs(Geometry& g,Desc cd) {
    auto *s=this;
    const auto drsMode=controls.drsMode;
    const bool blittable=true;
    const UINT w=g.width,h=g.height;
    @APPLY_DRS@
 }
 struct {
    UINT linearMode=0,drsMode=1;
    bool historyF16=true,renodx=true;
    float cosmetic=0;
    nr::renodx::Settings reno;
 } controls;
 UINT64 gridGeneration=0,controlGeneration=1,session220=2;
 bool gridVoted=false,gridReady=false;
 Gate controlsMutex;
 void change(auto sanitised) {
    auto* s=this;
    @EPOCH@
 }
 struct {int queue=0,buildQueue=1,device=0;} vk;
 struct {void join(){}} builder;
 bool failed=false,building=false,buildDone=false,infoBuilding=false;
 bool gridBuild=false,gridWait=false,gridStale=false;
 Gate buildMutex;
 std::string fp16Off;
 NrError::Kind buildErrorKind=NrError::Invalid;
 const char* buildError="injected";
 UINT64 buildBaseUsage=0;
 UINT64 budget=11805ull<<20;
 bool known=true,throwStart=false;
 ID3D12Resource texture;
 ID3D12Resource* result=&texture;
 NetworkKey net,buildKey;
 Geometry geometry;
 std::unique_ptr<int> runtime=std::make_unique<int>(1),built;
 std::unique_ptr<FrameBuffers> pending,builtBuffers;
 int launches=0,retired=0,installed=0,reads=0;
 UINT input=0,output=0,frameId=0;
 Session(){
    net.width=net.renoWidth=geometry.width=geometry.motionWidth=2560;
    net.height=net.renoHeight=geometry.height=geometry.motionHeight=1440;
    geometry.colourFormat=28;
    geometry.motionFormat=34;
    net.format=37;net.renodx=true;net.int4=true;
 }
 void ReleaseLater(std::unique_ptr<int>,UINT64){retired++;}
 UINT64 NetworkBytes(NetworkKey){return 3000ull<<20;}
 UINT64 FrameBytes(Geometry g){return UINT64(g.width)*g.height*64;}
 bool VramAdmits(UINT64 bytes,UINT,UINT,const char*,std::string& why,UINT64* use=nullptr,bool required=false){
    ++reads;
    if(use)*use=known?1:0;
    if(required && !known)return false;
    if(bytes>budget)why="insufficient budget";
    return bytes<=budget;
 }
 using ProductRuntime=int;
 std::mutex submitMutex;
 std::string buried;
 Hold<Geometry> geometryHold;
 std::unique_ptr<FrameBuffers> prepared;
 static constexpr int kDrainWaitMs=1;
 bool RebindStage(const NetworkKey&,const Geometry&){return false;}
 void UseBuffers(FrameBuffers&){assert(false);}
 void RetireGeometry(){assert(false);}
 UINT64 FrameBytes(Geometry g,Desc){return FrameBytes(g);}
 UINT64 FrameAllowance(Geometry){return 0;}
 bool Releasing(){return false;}
 void Drain(){assert(false);}
 void ReleasesDone(int){assert(false);}
 void LogNetworkTime(const char*){assert(false);}
 void ReleaseGeometry(){assert(false);}
 void ResetGpuMs(){assert(false);}
 void NoteError(const char*){}
 void RememberError(const char*){}
 auto TakeNetwork(const char*,UINT64&){assert(false);return std::move(runtime);}
 @FAILED@
 @NORMAL@
 @SERVES@
 void StartBuild(std::unique_ptr<int> old,UINT64,std::unique_ptr<FrameBuffers> f,bool keep){
    if(throwStart)throw std::bad_alloc();
    assert(!old && !building && keep==(vk.queue!=vk.buildQueue)); launches++; building=true; pending=std::move(f);
 }
 void done(int status=0){
    assert(building);buildDone=true;
    if(status!=1)built=std::make_unique<int>(42);
    if(!status)builtBuffers=std::move(pending);
 }
 void Install(){
    assert(!building && !buildDone && built);
    runtime=std::move(built);
    if(builtBuffers)geometry=builtBuffers->geometry;
    builtBuffers.reset();
    net=buildKey;
    installed++;
    buildHold={};
 }
 @LOGIC@
 bool frame(UINT w=0,UINT h=0,bool changeModel=false,UINT target=0,bool toggle=false,UINT vectors=0,bool drs=false){
    auto g=geometry;
    auto k=net;
    if(target){g.colourFormat=target;k.format=ColourFormat(target).vk;}
    if(changeModel)k.linear=!k.linear;
    if(toggle)k.int4=!k.int4;
    if(w){k.width=k.renoWidth=g.width=g.motionWidth=w;k.height=k.renoHeight=g.height=g.motionHeight=h;}
    if(vectors)g.motionFormat=vectors;
    if(drs) {
       applyDrs(g,{g.width,g.height,g.colourFormat});
       if(!vectors) {
           g.motionWidth=g.motionHeight=g.motionFormat=0;
           const Format mf{};
           auto *s=this;
           @KEEP_MOTION@
       }
       k.width=k.renoWidth=g.width; k.height=k.renoHeight=g.height;
    }
    std::string why;
    // Simulate dispatch only after production admission, never on a missing result.
    texture.tag=++input;
    auto* colour=&texture;
    MochizukiNrFrameInfo fi{};
    @ID@
    const auto* info=&fi;
    if (!EnsureFrameNetwork(k,g,&texture,why))return false;
    assert(geometry==g && Serves(k));
    struct {
        struct {UINT64 current_id=0,source_id=0;} origin;
        ID3D12Resource* colour=nullptr;
        struct {bool enabled=true,apply_model=true;} controls;
    } next;
    @ASSOCIATE@
    const unsigned submitted=next.colour->tag==next.origin.current_id;
    auto& job=next;
    struct {bool reuse=false;} stage,*runtime=&stage;
    std::atomic<unsigned> dispatches{submitted};
    @SOURCE@
    output=unsigned(job.origin.source_id);
    return true;
 }
 bool request(UINT w=2240,UINT h=1344) { return HoldPresentGrid(net.width,net.height,w,h,net.width==2560 ? 2560ull*1440*8 : 0); }
};
@HOST_TEST@
@AUDIT@
int main(){
 std::setbuf(stdout,nullptr);
 paired();
 audit();
 int total=0;
 for(int reverse=0; reverse<=1; ++reverse){
    const UINT ow=reverse?2240:2560, oh=reverse?1344:1440, ofmt=reverse?28:87;
    const UINT w=reverse?2560:2240, h=reverse?1440:1344, fmt=reverse?87:28;
    const int last=reverse?141:137;
    int missing=0;
    for(int change=1; change<=last; ++change){
        Session s;
        s.geometry.colourFormat=ofmt;
        s.net.format=ColourFormat(ofmt).vk;
        s.net.width=s.net.renoWidth=s.geometry.width=s.geometry.motionWidth=ow;
        s.net.height=s.net.renoHeight=s.geometry.height=s.geometry.motionHeight=oh;
        s.geometry.motionFormat=16;
        using Choice=Session::GridChoice;
        auto want=[&](int n){
            const UINT flags=n>=change?0u:MZ_NR_FRAME_FLAG_INT4;
            return s.SelectGrid(ow,oh,w,h,reverse?0:2560ull*1440*8,fmt,&s.texture,flags,16);
        };
        for(int n=1; n<last; ++n)
            assert(want(n)!=Choice::Ready && s.frame(0,0,false,0,n>=change) && s.output==UINT(n));
        s.done();
        const bool held=want(last)!=Choice::Ready;
        const bool served=held?s.frame(0,0,false,0,true):s.frame(w,h,false,fmt,true);
        if(!served){
            ++missing;
            std::printf("INT4 %d held=%d served=%d discarded=%d installed=%d\n",
                change,held,served,s.retired,s.installed);
        }else{
            assert(s.input==UINT(last) && s.output==s.input);
            // The revised candidate may complete only after the last stale vote.
            if(held){
                assert(s.retired==1 && !s.installed && s.net.width==ow && s.net.int4);
                assert(want(last+1)==Choice::Preparing && s.frame(0,0,false,0,true));
                s.done();
                assert(want(last+2)==Choice::Ready && s.frame(w,h,false,fmt,true));
            }
            assert(s.output==s.input && s.installed==1 && !s.net.int4 && s.net.width==w && s.net.height==h);
            assert(s.launches==(change==1?1:2) && s.geometry.colourFormat==fmt && s.geometry.motionFormat==16);
        }
    }
    std::printf("missing=%d/%d\n",missing,last);total+=missing;
 }

 assert(!total);
 // CoD2, single BGRA swapchain. A jitter-adjusted guide is RG32F on BOTH sides of the warp.
 // Replay the actual build lengths without waiting on wall clocks. No padding or stale image reuse.
 Session cod;
 cod.geometry.colourFormat=87; cod.net.format=44; cod.geometry.motionFormat=16;
 for(int i=0;i<2;++i){
    const UINT target=i ? 87 : 28, w=i ? 2560 : 2240, h=i ? 1440 : 1344;
    auto req=[&](){return cod.SelectGrid(cod.net.width,cod.net.height,w,h,i ? 0 : 2560ull*1440*8,target,
                                        &cod.texture,MZ_NR_FRAME_FLAG_INT4,16)!=Session::GridChoice::Ready;};
    const auto old=cod.runtime.get();
    for(int n=0;n<(i ? 140 : 136);++n) assert(req() && cod.frame() && cod.runtime.get()==old);
    cod.done();
    assert(cod.builtBuffers->geometry.motionFormat==16);
    assert(!req() && cod.frame(w,h,false,target) && cod.runtime.get()!=old);
    assert(cod.geometry.motionFormat==16 && cod.geometry.motionWidth==w && cod.geometry.motionHeight==h);
 }
 assert(cod.installed==2 && !cod.retired && cod.launches==2);
 for(int i=0;i<5;i++){
    Session no; no.geometry.motionFormat=16;
    if(i==0) no.geometry.motionFormat=41;
    if(i==1) no.geometry.motionWidth--;
    if(i==2) no.known=false;
    if(i==3) no.vk.buildQueue=no.vk.queue;
    if(i==4) no.geometry.bucketed=true;
    assert(!no.HoldPresentGrid(2560,1440,2240,1344,0,28) && !no.launches);
 }
 std::puts("CoD2 typed RG32F: 276 fresh old-grid frames, 2 switches, no missing results (builder replay)");
 // DX9 swaps the native BGRA8 input for the warped RGBA8 image. Never exchange red and blue.
 Session dx;
 dx.geometry.colourFormat=87;dx.net.format=44;
 for(int i=0;i<100;++i){
    const UINT target=i%2 ? 87 : 28, w=i%2 ? 2560 : 2240, h=i%2 ? 1440 : 1344;
    auto req=[&](){return dx.HoldPresentGrid(dx.net.width,dx.net.height,w,h,i%2 ? 0 : 2560ull*1440*8,target);};
    const auto old=dx.runtime.get();
    for(int n=0;n<71;++n) assert(req() && dx.frame() && dx.runtime.get()==old);
    dx.done();
    assert(dx.builtBuffers->resultDesc.Format==target);
    assert(!req() && dx.frame(w,h,false,target) && dx.runtime.get()!=old);
    assert(dx.geometry.colourFormat==target && dx.net.format==ColourFormat(target).vk);
 }
 assert(dx.installed==100 && !dx.retired && dx.launches==100);
 assert(!dx.HoldPresentGrid(2560,1440,2240,1344,0,10));
 dx.known=false;
 assert(!dx.HoldPresentGrid(2560,1440,2240,1344,2560ull*1440*8,28));
 std::puts("BGRA8: 100 swaps, 7100 retained frames, format and unknown budget vetoes");
 int kept=0;
 for(int n=1;n<=300;n++){
    Session s;
    for(auto shape:{std::pair{2240u,1344u},std::pair{1984u,1216u},std::pair{2560u,1440u}}){
      const auto [w,h]=shape;
      const auto prior=s.runtime.get();
      for(int i=0;i<n;i++){
        assert(s.request(w,h));
        if(i+1==n && n%2)s.done(); // completion races the current frame
        assert(s.frame() && s.runtime.get()==prior);
        kept++;
      }
      if(n%2==0)s.done();
      assert(!s.request(w,h));
      assert(s.frame(w,h) && s.runtime.get()!=prior && !s.gridBuild);
    }
    assert(s.installed==3 && s.launches==3 && !s.retired);
 }
 for(int i=0;i<10;i++) {
    Session s;
    if(i==0)s.vk.buildQueue=s.vk.queue;
    if(i==1)s.known=false;
    if(i==2)s.budget=10<<20;
    if(i==3)s.geometry.depthFormat=41;
    if(i==4)s.geometry.motionFormat=16;
    if(i==5)s.geometry.bucketed=true;
    if(i==6)s.geometry.firstPass=true;
    if(i==7)s.geometry.colourFormat=87;
    if(i==8)s.net.renoWidth=1440;
    if(i==9)s.result=nullptr;
    assert(!s.request() && !s.launches);
 }
 // The first foveated frame needs a full-resolution FP16 output in addition to the three warp targets.
 Session tight;
 tight.budget=(3000ull<<20)+2240ull*1344*(64+12)+kVramMarginBytes+2560ull*1440*8-1;
 assert(!tight.request() && !tight.launches);
 tight.budget++;
 assert(tight.request() && tight.launches==1);
 for(int err=1;err<=2;err++){
    Session s;auto old=s.runtime.get();
    assert(s.request() && s.frame());s.done(err);
    assert(s.request() && s.frame() && s.runtime.get()==old && !s.gridBuild && s.buildHold.active);
    assert(s.request() && s.frame() && s.launches==1);
 }
 Session model;
 assert(model.request() && model.frame());
 assert(model.request() && model.frame(0,0,true));
 model.done();
 assert(model.request() && model.frame(0,0,true));
 assert(model.runtime && model.retired==1 && !model.installed && !model.gridBuild);
 Session cancel;
 assert(cancel.request() && cancel.frame());cancel.done();
 assert(cancel.frame() && cancel.retired==1 && cancel.installed==0 && !cancel.gridBuild);
 Session resize;
 assert(!resize.request(1920,1080) && !resize.request(0,0) && !resize.request(16385,700));
 assert(!resize.launches);
 Session interrupted;
 assert(interrupted.request() && interrupted.frame());
 assert(interrupted.request(1984,1216) && interrupted.frame());
 assert(!interrupted.frame(1920,1080)); // never serve the current network at a mismatched geometry
 interrupted.done();
 assert(interrupted.frame() && interrupted.retired==1 && !interrupted.installed);
 Session replace;
 assert(replace.request() && replace.frame());replace.done();
 assert(replace.request(1984,1216) && replace.frame() && replace.retired==1);
 assert(replace.request(1984,1216) && replace.frame());replace.done();
 assert(!replace.request(1984,1216) && replace.frame(1984,1216) && replace.installed==1);
 using Choice=Session::GridChoice;
 auto vote=[](Session& s, UINT flags=MZ_NR_FRAME_FLAG_INT4, UINT fmt=28, UINT mv=34){
    return s.SelectGrid(2560,1440,2240,1344,2560ull*1440*8,fmt,&s.texture,flags,mv);
 };
 for(int failure=0;failure<3;++failure){
    Session s;
    if(!failure)s.vk.buildQueue=s.vk.queue;
    if(failure==1)s.known=false;
    if(failure==2)s.budget=1;
    for(int n=0;n<150;++n){
        assert(vote(s)==Choice::Deferred && s.frame() && s.output==s.input && !s.launches);
        ++tick;
    }
    assert(s.reads==(failure?1:0));
    tick+=kVramRetryMs;
    s.vk.buildQueue=1;s.known=true;s.budget=11805ull<<20;
    assert(vote(s)==Choice::Preparing && s.frame());s.done();
    assert(vote(s)==Choice::Ready && s.frame(2240,1344));
    assert(s.installed==1 && s.output==s.input && s.launches==1);
 }
 // Only network/allocation controls advance the epoch, including changes
 // which were reverted before the vote. Post processing must not starve it.
 for(int fault=0;fault<10;++fault){
    Session s;
    assert(vote(s)==Choice::Preparing && s.frame());
    auto c=s.controls;
    const auto original=c;
    for(int i=0;i<250;++i){
        c.cosmetic+=0.05f;
        s.change(c);
        assert(s.controlGeneration==1 && vote(s)==Choice::Preparing && s.frame() && s.output==s.input);
    }
    s.done();
    if(fault==0)c.historyF16=false;
    if(fault==1)c.linearMode=1;
    if(fault==2)c.drsMode=0;
    if(fault==3)c.renodx=false;
    if(fault==4)c.reno.source_encoding=1;
    if(fault==5)c.reno.linear_unit_nits=80;
    if(fault==6)c.reno.resolution_scale=.75f;
    if(fault==7)c.reno.follow_input_res=true;
    if(fault==8)c.reno.passes=2;
    s.change(c);
    s.change(original);
    if(fault<9) {
        assert(s.controlGeneration==3 && vote(s)==Choice::Deferred && s.frame() && s.retired==1);
        assert(vote(s)==Choice::Preparing && s.frame());
        s.done();
    } else assert(s.controlGeneration==1 && !s.retired);
    assert(vote(s)==Choice::Ready && s.frame(2240,1344) && s.installed==1 && s.output==s.input);
 }
 // Late change to any identity component must invalidate that exact candidate.
 for(int fault=0;fault<14;++fault){
    Session s;
    assert(vote(s)==Choice::Preparing && s.frame());s.done();
    if(fault==0)++s.controlGeneration;
    if(fault==1)s.controls.historyF16=false;
    if(fault==2)s.controls.reno.passes=2;
    if(fault==3)s.controls.reno.linear_unit_nits=80;
    if(fault==4)s.controls.reno.source_encoding=1;
    if(fault==5)s.builtBuffers->resultDesc.Width--;
    if(fault==6)s.builtBuffers->geometry.motionWidth--;
    if(fault==7)s.builtBuffers->geometry.motionFormat=16;
    if(fault==8)s.texture.desc.Layout=3;
    if(fault==9)s.builtBuffers->geometry.colourFormat=87;
    if(fault==10)s.builtBuffers->resultDesc.Format=87;
    const UINT flags=fault==11?MZ_NR_FRAME_FLAG_ORIGINAL_MODEL:fault==12?MZ_NR_FRAME_FLAG_EXPERIMENTAL:MZ_NR_FRAME_FLAG_INT4;
    assert(vote(s,flags,28,fault==13?16:34)==Choice::Deferred && s.frame());
    assert(!s.installed && s.retired==1 && !s.gridBuild && !s.buildHold.active && !s.gridRetry.active);
 }
 for(int gate=0;gate<2;++gate){
    Session s;
    assert(vote(s)==Choice::Preparing && s.frame());s.done();
    auto& lock=gate?s.buildMutex:s.controlsMutex;
    lock.blocked=true;
    assert(vote(s)==Choice::Deferred && s.frame() && !s.installed && !s.retired);
    lock.blocked=false;
    assert(vote(s)==Choice::Ready && s.frame(2240,1344) && s.installed==1);
 }
 // Completion already published at the choice must not be lost to an
 // unrelated status reader between that choice and the frame admission.
 Session polled;
 assert(vote(polled)==Choice::Preparing && polled.frame());polled.done();
 assert(vote(polled)==Choice::Ready);
 polled.buildMutex.blocked=true;
 assert(polled.frame(2240,1344) && polled.installed==1 && polled.output==polled.input);
 polled.buildMutex.blocked=false;
 Session failedStart;
 failedStart.throwStart=true;
 assert(vote(failedStart)==Choice::Deferred && failedStart.frame() && failedStart.gridRetry.active);
 failedStart.throwStart=false;
 for(int i=0;i<500;++i)
    assert(vote(failedStart)==Choice::Deferred && failedStart.frame() && !failedStart.launches);
 tick+=kVramRetryMs;
 assert(vote(failedStart)==Choice::Preparing && failedStart.frame());failedStart.done();
 assert(vote(failedStart)==Choice::Ready && failedStart.frame(2240,1344) && failedStart.installed==1);
 // A failed late warp/allocation leaves the old frame admissible and backs off.
 Session warp;
 assert(vote(warp)==Choice::Preparing && warp.frame());warp.done();
 assert(vote(warp)==Choice::Ready && warp.frame() && warp.retired==1 && warp.gridRetry.active);
 for(int n=0;n<500;++n)assert(vote(warp)==Choice::Deferred && warp.frame() && warp.launches==1);
 tick+=kVramRetryMs;
 assert(vote(warp)==Choice::Preparing && warp.frame());warp.done();
 assert(vote(warp)==Choice::Ready && warp.frame(2240,1344) && warp.installed==1 && warp.output==warp.input);
 Session oom;
 assert(vote(oom)==Choice::Preparing && oom.frame());oom.done(1);oom.buildErrorKind=NrError::OutOfMemory;
 assert(vote(oom)==Choice::Deferred && oom.frame() && oom.gridRetry.active);
 tick+=kOomRetryMs[0];
 assert(vote(oom)==Choice::Preparing && oom.frame());oom.done();
 assert(vote(oom)==Choice::Ready && oom.frame(2240,1344) && oom.installed==1);
 std::puts("Frame-aware grid: settings, output and motion refused, fresh fallback, OOM/VRAM/lock recovery, final model installed");
 Session lost;
 assert(lost.request() && lost.frame());lost.done(1);lost.buildErrorKind=NrError::DeviceLost;
 try{lost.frame();assert(false);}catch(const NrError&){}
 std::printf("AC4: 900 swaps, %d current frames retained; cancellation, replacement, errors and 13 fallback checks passed.\n",kept);
}
"""
amd = root/'amd'
fov = (amd/'Foveation.h').read_text(encoding='utf-8')
guides = (root/'backend/MochizukiGuides.h').read_text(encoding='utf-8')
frame = (amd/'AmdPreSr.h').read_text(encoding='utf-8')
for name, value in {
    'HOST_TEST': Path(__file__).with_name('grid222.inc').read_text(encoding='utf-8'),
    'AUDIT': Path(__file__).with_name('grid_audit222.inc').read_text(encoding='utf-8'),
    'BUCKET_CONSTANTS': extract('constexpr UINT kBucketAlign', '// Held by a network build'),
    'BUCKET': extract('    struct Bucket\n', '    // Colour and motion formats'),
    'DRS': extract('    void DrsExtent(', '    // What a frame has put on the queues'),
    'APPLY_DRS': extract('                // A completed explicit Present vote', '            }\n            // Exact geometry'),
    'KEEP_MOTION': extract('            const bool keepMotion = !mf.vk', "            // The game's depth, with its vectors"),
    'OBSERVE': extract('        if (fi.motion || api->presentWidth', '        return RecordProducer(', backend),
    'NORMAL': extract('    bool EnsureNetwork(', '    // A frame like g before it comes'),
    'FAILED': extract('    void BuildFailed()', '    // ', runtime),
    'PRESETS': extract('struct Axis\n', 'inline constexpr char Shader[]',fov),
    'SEED': str(int(os.environ.get('LEMMY_AUDIT_SEED','222'),0) % (1 << 32))+'u',
    'ID': extract('    fi.frame_id = ++frameId;', '\n', backend),
    'ASSOCIATE': extract('            next.origin.current_id = info->frame_id;', '            next.continuity = keep;'),
    'SOURCE': extract('        if (!runtime->reuse && job.controls.enabled', '        const nr::Preprocess& prep'),
    'EXPORT': extract('int32_t MochizukiNrHoldGridFrame(', '// Optional sibling export, keeping'),
    'MOTION': extract('    void PrepareGridMotion(', "    // f's guides, with", guides),
    'FRAME': extract('struct Frame\n', 'struct LookSettings', frame),
    'WARP': extract('    void PrepareGrid(', '    // Before SR: the step', fov),
    'POINTER': extract('    int32_t (*holdGridFrame)', '    int32_t (*holdGridTyped)',backend),
    'HOST': extract('bool MochizukiBackend::HoldPresentGrid(', 'bool MochizukiBackend::SendControls(', backend)
            .replace('MochizukiBackend::',''),
    'PRESENT': extract('        AmdPreSr::Frame::GridSettings gridSettings;', '        gridWatch.Choice(grid);', present),
    'ELIGIBLE': extract('            in.frameReuseEligible = flowValid', '\n', present),
    'ASSIGN': extract('        in.grid = gridSettings;', '\n', present),
    'FROZEN': extract('        const MochizukiFrameSettings mz = frame.grid.passes','        fi.transfer_strength',backend),
    'TEMPORAL': extract('    const bool temporalOn = frame.grid.passes', '    const bool temporal =',backend),
    'JITTER': extract('            const bool jitterOn = ','            // Every frame',backend),
    'LOGIC': logic,
    'EPOCH': extract('        const auto& old = s->controls;', '        return int32_t(MZ_NR_OK);'),
    'KEY': extract('struct NetworkKey\n', '// Track the actual inputs accepted'),
    'GEOMETRY': extract('struct Geometry\n', "// A file's bytes"),
    'SERVES': extract('    bool Serves(const NetworkKey& key)', "    // A finished build's network"),
    'DELAYS': extract('constexpr ULONGLONG kOomRetryMs', 'constexpr ULONGLONG kVramRetryMs').split('// A build')[0]
              + extract('constexpr ULONGLONG kVramRetryMs', '\n'),
    'HOLD': extract('template <class Key> struct Hold', 'struct Session\n'),
}.items():
    src = src.replace('@'+name+'@',value)
with tempfile.TemporaryDirectory() as d:
    exe = str(Path(d) / 'fov')
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++20','-O2','-Wall','-Wextra','-Werror',
                    '-I',str(root/'backend/mochizuki_runtime'),'-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-x','c++','-','-o',exe],
                   check=True,input=src,text=True)
    subprocess.run([exe],check=True)
