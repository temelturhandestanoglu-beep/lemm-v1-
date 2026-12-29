"""Pre-SR Frame Reuse. Run the host's actual frame setup and the Vulkan scheduler on the recording stub."""
import os
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
stub = here / 'frame_reuse_anchor'
core = root / 'third_party/mochizuki/windows/src/core'
backend = root / 'OptiScaler/dlssnr/backend'
api = backend / 'mochizuki_runtime'
host = (backend / 'MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
header = (backend / 'MochizukiBackend.h').read_text(encoding='utf-8-sig')
frame = (backend.parent / 'amd/AmdPreSr.h').read_text(encoding='utf-8-sig')
fixture = (stub / 'anchor_test.cpp').read_text(encoding='utf-8')


def cut(src, start, end):
    pos = src.index(start)
    return src[pos:src.index(end, pos)]


cpp = r"""
#include "MochizukiNrApi.h"
#include "MochizukiNrControls.h"
#include "Continuity.h"
#include "../Status222.h"
#include "../../misc/Benchmark222.h"
namespace Status222=DlssNr::Status222;
namespace DlssNr::AmdBridge { void DiscardRecording(void*){} }
#include <cassert>
#include <cstring>
#include <memory>
#include <mutex>
#include <utility>
@helpers@
} // namespace

using UINT = unsigned;
using ULONGLONG = uint64_t;
using D3D12_RESOURCE_STATES = int;
constexpr int D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE = 1;
struct D3D12_RESOURCE_DESC { UINT Width=3840,Height=2160; };
struct ID3D12Resource { D3D12_RESOURCE_DESC GetDesc(){return {};} } game, vectors;
struct ID3D12GraphicsCommandList {} list;
using ID3D12CommandList=ID3D12GraphicsCommandList;
struct ID3D12CommandQueue { void AddRef(){} void Release(){} };
bool SameObject(void* a,void* b){return a==b;}
namespace MochizukiCut {
    struct Proof { std::atomic<uint64_t> receipt{0}; };
    Proof& Pending(){static Proof p;return p;}
    void ClearPendingEnqueueIf(void*,void*){}
    void ClearPendingEnqueueIfSubmitted(UINT,ID3D12CommandList* const*){}
}
namespace AmdPreSr { @frame@ }
#define LOG_WARN(...)
template<class... T> void LOG_ERROR(T...) {}
#define LOG_INFO(...)
ULONGLONG GetTickCount64() {static ULONGLONG now;return now+=16;}
struct Config {
    static Config* Instance(){static Config c;return &c;}
    struct { bool value_or_default(){return true;} } MochizukiTemporal,MochizukiJitterHistory;
    struct { bool on=true;bool value_or_default(){return on;} } MochizukiUseDepth, LemmyAutoPostDetail{false};
};
struct MochizukiFrameSettings { UINT passes=1,flags=0; };
MochizukiFrameSettings MochizukiFrame(Config&){return {};}
struct MochizukiGuides {
    struct Out { ID3D12Resource* motion; int motionState; };
    float dx=0,dy=0;
    explicit MochizukiGuides(void*){}
    Out Prepare(void*,AmdPreSr::Frame& f,bool,float x,float y){
        dx=x;dy=y;return {f.motion,f.motionState};
    }
};

struct Backend {
    @fields@
    @pending@
    std::atomic<bool> historyResetPending=false,exiting=false;
    ID3D12CommandQueue* queue=nullptr;
    DlssNr::Continuity::Monitor continuity;
    enum { DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R16G16_FLOAT=34, DXGI_FORMAT_R32G32_FLOAT=16 };
    struct Api {
        unsigned presentMotion=DXGI_FORMAT_UNKNOWN;
        UINT presentWidth=0,presentHeight=0;
        MochizukiNrApi table{};
        PFN_MochizukiNrGetFrameOrigin getFrameOrigin=nullptr;
        unsigned exposureMask=0;
        bool anyQueue=false;
        std::atomic<bool> discardExposure=false;
        int32_t (*retireOnQueue)(void*,void*,ID3D12CommandQueue*)=nullptr;
        MochizukiNrControls controlsSent{};
        bool controlsSentValid=true,setExposure=false;
        bool dualHaloAccepted=false, lastDualHalo=false;
        uint32_t (*getFeatures)()=[](){return MOCHIZUKI_NR_FEATURE_FRAME_REUSE;};
        void CaptureExposure(void*,const AmdPreSr::Frame&){}
    } store,*api=&store;
    void *session=this,*device=nullptr;
    ID3D12GraphicsCommandList* cmd=&list;
    uint64_t frameId=0;
    bool ownLists=false,firstPassRefused=false,failedSplit=false;
    ID3D12Resource* firstPass=nullptr;
    struct { bool firstPass=false; } settings;
    UINT FrameInfoSize(){return sizeof(MochizukiNrFrameInfo);}
    unsigned attempts=0,failures=0;
    bool hasHandle=false;
    static inline const char* reason="continuity: incompatible active rectangle";
    MochizukiNrFrameInfo info{},firstAttempt{};
    Backend(unsigned mode=1,unsigned frames=1){
        api->controlsSent.reno_nr_enabled=api->controlsSent.apply_model=api->controlsSent.reno_passes=1;
        api->controlsSent.reno_frame_reuse=1;
        api->controlsSent.reno_frame_reuse_mode=mode;
        api->controlsSent.reno_frame_reuse_frames=frames;
        api->table.GetLastError=[](char* dst,uint32_t size)->int32_t{
            std::snprintf(dst,size,"%s",reason);return MZ_NR_OK;
        };
        api->table.PrepareFrame=[](void* ctx,const MochizukiNrFrameInfo* in,MochizukiNrJob* job)->int32_t{
            auto& b=*static_cast<Backend*>(ctx);
            b.info=*in;
            if(++b.attempts==1) b.firstAttempt=*in;
            if(b.failures){
                --b.failures;
                if(b.hasHandle) job->handle=ctx;
                return MZ_NR_UNAVAILABLE;
            }
            job->handle=ctx;job->private_output=&game;return MZ_NR_OK;
        };
    }
    ID3D12Resource* RecordProducer(void*,void*,void*){std::abort();}
    ID3D12Resource* FinishRecord(void*,void*,void*){return failedSplit?nullptr:&game;}
    void SetStatus(const char*){}
    @origin@
    @hooks@
    void arm(){pendingJobInfo={this,cmd};pendingList=cmd;}
    ID3D12Resource* record(const AmdPreSr::Frame& frame){
        attempts=0;
        @pending_reset@
        assert(!previousPending && !sameList);
        @setup@
        if(frameRc!=MZ_NR_OK || !job.handle || !job.private_output) return nullptr;
        @finish@
        return result;
    }
};

AmdPreSr::Frame input(){
    AmdPreSr::Frame f;
    f.colour=&game; f.motion=&vectors;
    f.width=2560; f.height=1440; f.motionWidth=3840; f.motionHeight=2160;
    return f;
}
void transitions(const nr::HostDevice& host,const std::string& shaders,UINT mode,UINT period,bool switchGuard=false){
    using namespace nr::frame_reuse;
    Backend b(mode,period-1);
    auto f=input();
    Stage::Config c;
    c.width=f.width; c.height=f.height;
    c.frame_format=VK_FORMAT_R16G16B16A16_SFLOAT;
    c.guides={f.motionWidth,f.motionHeight,1,1};
    c.period=period;c.bidi=false;c.uni_whole=mode==2;c.delay=true;c.fwd_check=true;c.scrgb=true;
    Stage stage(host,c,shaders);
    StageFrame sf;
    sf.colour=image(c.frame_format,f.width,f.height);
    sf.output=image(c.frame_format,f.width,f.height);
    sf.motion=image(VK_FORMAT_R16G16_SFLOAT,f.motionWidth,f.motionHeight);
    sf.motion_scale_x=sf.motion_scale_y=1.f;
    unsigned since=0;
    for(unsigned i=0;i<2048;++i){
        // Insert cuts at every phase, including a split with unfinished work.
        const auto k=i%53;
        f.continuityCrop=k>=9 && k<42;
        f.height=f.continuityCrop?1080:1440;
        f.motionHeight=f.continuityCrop?1620:2160;
        f.width=(k>=23&&k<31)?2240:2560;
        f.motionWidth=f.width*3/2;
        f.reset=k==7;
        f.jitterX=i%2?.25f:-.25f;
        b.api->dualHaloAccepted=switchGuard && k>=14 && k<19;
        assert(b.record(f));
        const bool restart=i==0 || k==7 || k==9 || k==23 || k==31 || k==42 || (switchGuard && (k==14 || k==19));
        assert(bool(b.info.reset)==restart);
        assert(b.attempts==1 && b.info.frame_id==i+1);
        assert(b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID);
        assert(bool(b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_CONTINUITY)==f.continuityCrop);
        assert(b.info.motion_width==f.motionWidth && b.info.motion_height==f.motionHeight);
        assert(b.guides->dx==(restart?0.f:i%2?-.75f:.75f));
        if(restart) since=0;
        sf.reset=b.info.reset;
        sf.meter_width=f.width;sf.meter_height=f.height;
        auto head=new_list();
        auto result=stage.record(head,sf,[&](VkCommandBuffer cmd,const StageFrame& in){
            assert(in.reset==restart);
            const auto split=stage.split();
            auto last=split.rest_count?split.rest[split.rest_count-1]:split.tail?split.tail:cmd;
            vkstub::events()[last].push_back({vkstub::Event::Note,VK_NULL_HANDLE,i});
            return 1u;
        },{});
        assert(result.ok && !result.shown_late && result.network_calls==(since%period==0));
        if(restart){
            long long newest=-1;
            walk(head,[&](long long frame){newest=frame;});
            assert(result.completed && newest==i);
        }
        ++since;
    }
    stage.flush(new_list());
}

int main(){
    @host@
    for(UINT mode:{1,2}) for(UINT period=2;period<=8;++period) transitions(host,shaders.string(),mode,period);
    // Change the accepted guard mid-period. Even a split with work pending must show the new anchor.
    for(UINT mode:{1,2}) for(UINT period=2;period<=8;++period) transitions(host,shaders.string(),mode,period,true);
    // No extra resets when a configured schedule cannot run here.
    for(UINT mode:{0,1,2,3}){
        Backend off(mode);
        auto in=input();
        if(mode==1) off.api->controlsSent.reno_passes=2;
        if(mode==2){
            off.api->controlsSent.reno_passes_mode=1;
            off.api->controlsSent.reno_fast_method=4;
        }
        assert(off.record(in) && !off.info.reset);
        off.api->dualHaloAccepted=true;
        in.motionWidth=0;in.motionHeight=0;
        assert(off.record(in) && !off.info.reset);
    }
    for (bool enabled:{false,true}) {
        Backend pair(2);
        auto& a=pair.api->controlsSent;
        a.reno_frame_reuse=enabled;
        a.reno_passes_mode=1;
        a.reno_fast_method=4;
        a.reno_fast_interleaved_passes=2;
        a.reno_fast_interleaved_preset=2;
        auto picture=input();
        auto verify=[&](bool fresh){
            assert(pair.record(picture) && pair.attempts==1);
            assert(bool(pair.info.reset)==fresh);
        };
        ID3D12Resource depth;
        picture.depth=&depth;
        a.reno_fast_strength=2.f;
        verify(true);verify(false);
        assert(!pair.info.depth);
        pair.api->dualHaloAccepted=true;
        verify(false);
        pair.api->dualHaloAccepted=false;
        verify(false);
        a.reno_fast_strength=3.f;
        verify(false);
        assert(pair.info.depth==&depth);
        Config::Instance()->MochizukiUseDepth.on=false;
        verify(false);assert(!pair.info.depth);
        Config::Instance()->MochizukiUseDepth.on=true;
        picture.fastMotionAvailable=false;
        verify(false);assert(!pair.info.depth);
        picture.fastMotionAvailable=true;
        a.reno_fast_strength=2.f;
        verify(false);assert(!pair.info.depth);
        picture.motionHeight=1440;verify(true);verify(false);
        picture.height=1080;picture.continuityCrop=true;verify(true);verify(false);
        picture.reset=true;verify(true);picture.reset=false;verify(false);
        picture.frameReuseEligible=false;verify(true);
        picture.frameReuseEligible=true;verify(true);verify(false);
        picture.continuityCrop=false;picture.height=1440;verify(true);verify(false);
        a.reno_passes_mode=0;verify(true);verify(false);
        a.reno_passes_mode=1;verify(true);verify(false);
    }
    {
        Backend post;
        auto inputFrame = input();
        auto check = [&](bool expected) {
            assert(post.record(inputFrame));
            assert(bool(post.info.flags & MOCHIZUKI_NR_FRAME_FLAG_POST_DETAIL) == expected);
        };
        inputFrame.afterUpscale = true;
        inputFrame.postMotionConfirmed = true;
        check(false);
        Config::Instance()->LemmyAutoPostDetail.on = true;
        check(true);
        inputFrame.postMotionConfirmed = false;
        check(false);
        inputFrame.postMotionConfirmed = true;
        inputFrame.fastMotionAvailable = false;
        check(false);
        inputFrame.fastMotionAvailable = true;
        inputFrame.motion = nullptr;
        check(false);
        inputFrame = input();
        check(false);
        Config::Instance()->LemmyAutoPostDetail.on = false;
    }
    Backend b;
    auto f=input();
    assert(b.record(f) && b.info.reset);
    assert(b.record(f) && !b.info.reset);
    f.motionWidth=f.motionHeight=0;
    assert(b.record(f) && b.info.reset);
    f.motionWidth=f.width; f.motionHeight=f.height;
    assert(b.record(f) && !b.info.reset);
    f.frameReuseEligible=false;
    assert(b.record(f) && !(b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID));
    // A valid foveated guide is not eligible for Frame Reuse. A warming guide is invalid for both.
    assert(!(b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION));
    f.fastMotionAvailable=false;
    assert(b.record(f) && (b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION));
    assert((b.info.flags & MZ_NR_FRAME_FLAG_TEMPORAL) && b.info.motion);
    f.fastMotionAvailable=true;
    f.frameReuseEligible=true;
    assert(b.record(f) && b.info.reset && !(b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_NEUTRAL_MOTION));
    b.failedSplit=true;
    assert(!b.record(f));
    b.failedSplit=false;
    assert(b.record(f) && b.info.reset);
    b.failures=1;
    assert(!b.record(f) && b.attempts==1);
    assert(b.record(f) && b.info.reset);
    f.continuityCrop=true;
    assert(b.record(f) && b.info.reset);
    assert(b.record(f) && !b.info.reset);
    // Only an explicit pre-job capacity refusal is retryable, exactly once on this frame.
    b.failures=1;
    assert(!b.record(f) && b.attempts==1); // malformed input
    b.reason=DlssNr::Continuity::RetryNormal;
    b.hasHandle=true;b.failures=1;
    assert(!b.record(f) && b.attempts==1); // already claimed
    auto begin=[&](UINT n,UINT h){
        auto a=b.continuity.BeginExtent({},2560,h,n,n*16000,4.,[](auto...){return true;});
        b.continuity.Finish(true);
        return a.keep;
    };
    for(UINT n=1;n<=33;++n) assert(!begin(n,1440));
    assert(begin(34,1080) && b.continuity.Keeping());
    b.hasHandle=false;b.failures=1;
    assert(b.record(f) && b.attempts==2 && b.info.reset);
    assert(b.firstAttempt.frame_id==b.info.frame_id && b.firstAttempt.command_list==b.info.command_list);
    assert((b.firstAttempt.flags ^ b.info.flags)==MOCHIZUKI_NR_FRAME_FLAG_CONTINUITY);
    assert(b.info.flags & MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID);
    b.continuity.Finish(true); // successful ordinary result cannot keep retrying a rejected crop
    assert(!b.continuity.Keeping());
    assert(!begin(35,1080));
    f.continuityCrop=false;
    assert(b.record(f) && !b.info.reset);
    f.continuityCrop=true;
    b.failures=2;
    assert(!b.record(f) && b.attempts==2);
    assert(b.record(f) && b.info.reset);
    ID3D12CommandList other;
    b.arm();b.ListRecycled(&other);
    assert(b.pendingJobInfo.job && !b.historyResetPending);
    b.ListRecycled(&list);
    assert(!b.pendingJobInfo.job && b.record(f) && b.info.reset);
    ID3D12CommandList* lists[]={&other,&list};
    b.api->table.Retire=[](void*,void*)->int32_t{return MZ_NR_FAILED;};
    b.arm();b.Submitted(nullptr,1,lists);
    assert(b.pendingJobInfo.job && !b.historyResetPending);
    b.Submitted(nullptr,2,lists);
    assert(!b.pendingJobInfo.job && b.record(f) && b.info.reset);
    b.api->table.Retire=[](void*,void*)->int32_t{return MZ_NR_OK;};
    b.arm();b.Submitted(nullptr,2,lists);
    assert(!b.pendingJobInfo.job && b.record(f) && !b.info.reset);
    for(int fault=0;fault<10;++fault) {
        using namespace DlssNr::Status222;
        static int test;
        test=fault;
        Backend probe;
        probe.api->table.Retire=[](void*,void*)->int32_t{return test==7 ? MZ_NR_FAILED : MZ_NR_OK;};
        if(fault!=5)probe.api->getFrameOrigin=[](void*,void*,MochizukiNrFrameOrigin* out){
            out->current_id=test==6?40:41;
            out->source_id=test==1?40:41;out->age=test==1?1:0;return 0;
        };
        monitor.Clear();
        auto epoch=monitor.Ticket();
        auto& meter=LemmyBench222::meter;
        assert(meter.Begin(LemmyBench222::Source::Base,10,false,false,true));
        probe.arm();probe.pendingJobInfo.inputId=41;probe.pendingJobInfo.modelEnabled=test!=8;
        probe.pendingJobInfo.reservation=8;
        MochizukiCut::Pending().receipt=test==2?8+3:test==3?8+1:test==4?16+4:8+4;
        auto stamp=GetTickCount64();monitor.Read(stamp);
        Sample row;row.width=100;row.height=50;
        probe.ObserveRecord(&list,View{row,stamp,epoch},meter.Token());
        probe.Submitted(nullptr,1,lists);
        assert(!meter.Start() && !monitor.Read(stamp).valid);
        if(test==9)monitor.Clear();
        probe.Submitted(nullptr,2,lists);
        const auto state=monitor.Read(GetTickCount64());
        assert(state.valid==(test!=9));
        assert((meter.Start()!=0)==(test<2));
        if(test!=9){
            const auto &r=state.frame.receipt;
            assert(r.Valid()==(test<2));
            if(test==0) assert(r.output==Output::Current);
            if(test==1) assert(r.output==Output::Delayed && r.source==40);
            if(test==2||test==8)assert(r.output==Output::Bypass);
        }
        assert(meter.Finish(nullptr));
    }
    for(bool stale : {false,true}){
        using namespace DlssNr::Status222;
        Backend probe;
        monitor.Clear();
        auto epoch=monitor.Ticket();
        auto stamp=GetTickCount64();
        auto& meter=LemmyBench222::meter;
        assert(meter.Begin(LemmyBench222::Source::Base,10,false,false,true));
        meter.Model(meter.Token(),20,true,false,epoch,100,50,0,41);
        assert(meter.Start());
        probe.arm();probe.pendingJobInfo.reservation=24;
        Sample row;row.width=100;row.height=50;
        probe.ObserveRecord(&list,View{row,stamp,epoch},meter.Token());
        if(stale)monitor.Clear();
        monitor.Read(stamp);
        monitor.Publish(monitor.Ticket(),[&]{return View{row,stamp};});
        probe.ListRecycled(&other);
        assert(monitor.Read(stamp).valid);
        probe.ListRecycled(&list);
        LemmyBench222::Samples stopped;
        assert(meter.Finish(&stopped) && stopped.run.changed);
        assert(!probe.observation.reservation && monitor.Read(stamp).valid==stale);
    }
    std::puts("PASS recycled SR lists invalidate only the pending measurement and matching status");
    std::puts("PASS SR submitted vs recorded, ten source, diagnostic, retire and generation cases");
    std::puts("PASS reuse217: 57344 recordings, 2 uni modes, all 7 periods, 4K motion, crop/guide resets and failed jobs");
}
"""
hooks = (cut(host, 'void MochizukiBackend::ObserveRecord(', '// Any thread, from inside a proxy')
         + cut(host, 'void MochizukiBackend::ListRecycled(', '// Stops OnListRecycled')
         + cut(host, 'void MochizukiBackend::ResetHistoryNow()', 'std::string MochizukiBackend::Status()'))
cpp = (cpp.replace('@helpers@', cut(fixture, '#include "nr_frame_pair.hpp"', 'Outcome run('))
       .replace('@pending@', cut(header, '    struct PendingJobInfo', '    // mochizuki\'s guides'))
       .replace('@origin@',cut(header,'    struct FrameOrigin','    FrameOrigin ReadOrigin()')+
                cut(host,'MochizukiBackend::FrameOrigin MochizukiBackend::ReadOrigin()', 'void MochizukiBackend::SubmitOwnLists(').replace(
                    'MochizukiBackend::',''))
       .replace('@hooks@', hooks.replace('void MochizukiBackend::', 'void '))
       .replace('@pending_reset@', cut(host, '    bool previousPending = false;', '    if (sameList)'))
       .replace('@frame@', cut(frame, 'struct Frame\n', 'struct LookSettings'))
       .replace('@fields@', cut(header, '    std::unique_ptr<class MochizukiGuides>', '    bool repeatLogged'))
       .replace('@setup@', cut(host, '    D3D12_RESOURCE_DESC desc = frame.colour->GetDesc();',
                              '    if (frameRc != MZ_NR_OK || !job.handle || !job.private_output)'))
       .replace('@finish@', cut(host[host.index('ID3D12Resource* MochizukiBackend::Record('):], '    if (ownLists)\n    {', '    static uint64_t recordEvalCount'))
       .replace('@host@', cut(fixture, '// Dummy SPIR-V', '    const std::vector<Mode> modes')))
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path / 'test.cpp').write_text(cpp)
    subprocess.run(['g++', '-std=c++20', '-pthread', '-Wall', '-Werror', '-Wno-unused-variable',
                    '-Wno-misleading-indentation', '-Wno-missing-field-initializers', '-Wno-sign-compare',
                    '-Wno-unused-function', '-no-pie', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS'], '-I', str(api), '-I', str(core), '-I', str(backend),
                    '-I', str(stub), 'test.cpp', str(core / 'nr_frame_reuse.cpp'), str(stub / 'vk_stub.cpp'),
                    '-o', 'test'], check=True, cwd=tmp)
    subprocess.run([str(path / 'test')], cwd=tmp, env=dict(os.environ, TMPDIR=tmp), check=True)
