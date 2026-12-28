"""Exercise the actual pre-SR admission block with simulated NGX inputs and clock."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
base = root / 'OptiScaler/dlssnr'
src = (base / 'amd/AmdBridge.cpp').read_text(encoding='utf-8-sig')
def block(a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]
gate = block('    const bool selected = policy.MochizukiContinuity', '    static UINT drsWidth')
status = block('    if (policy.MochizukiContinuity.value_or_default() && !afterUpscale)\n        b->continuity.Finish(',
               '    if (!replacement && (!f.colour')
assert 'BeginExtent(' in gate and 'CompatibleExtentGrid(' in gate
assert 'continuity.keep ? continuity.capacityWidth : ' in block('replacement = foveation->Unwarp', 'catch (')
assert 'displayMotionDeclared = f.motionWidth && f.motionHeight' in block('const auto motion = f.motion', '// Let SR')
assert 'motionX || motionY' in block('// All vector consumers', '    const bool dynamicResolution =')
gate = gate.replace('DlssNr::Continuity::StampUs()', 'this->tick')
cpp = r"""
#include "Continuity.h"
#include "ContinuityReuse.h"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <string>
#include <utility>
#include <limits>
template<class... T> void logmsg(T&&...) {}
#define LOG_INFO(...) logmsg(__VA_ARGS__)
using UINT = uint32_t;
enum { DXGI_FORMAT_R11G11B10_FLOAT=26, DXGI_FORMAT_R16G16B16A16_FLOAT=10, DXGI_FORMAT_R16G16_FLOAT=34,
       DXGI_FORMAT_R8G8B8A8_UNORM=28, DXGI_FORMAT_B8G8R8A8_UNORM=87,
       NVSDK_NGX_DLSS_Feature_Flags_IsHDR=1, NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=2,
       NVSDK_NGX_Result_Success=1 };
constexpr const char* NVSDK_NGX_Parameter_FrameTimeDeltaInMsec="ngx-ms";
struct Params {
    float ngx=0, fsr=0;
    int Get(const char* name,float* out) {
        *out=std::string(name)=="ngx-ms" ? ngx : fsr;
        return *out != 0;
    }
};
enum class API {DX12,Other};
enum class SwapchainInteropApi {None,Other};
template<class T> struct Opt {T v{}; T value_or_default()const{return v;}};
using namespace DlssNr::Continuity;
bool workerReady=true;
bool PersonRunning(){return workerReady;}
struct Policy {
    Opt<bool> MochizukiContinuity{true}, MochizukiFrameReuse, NrPersonPartition, MochizukiPreprocess,
        MochizukiTemporal{true}, MochizukiJitterHistory, MochizukiRenoFollowInputRes;
    Opt<UINT> MochizukiRenoSourceEncoding, MochizukiRenoPasses{1}, MochizukiRenoFastMethod, MochizukiRenoPassesMode,
        MochizukiFrameReuseMode{1}, MochizukiFrameReuseFrames{1};
    Opt<int> NrFoveation;
    Opt<std::string> MochizukiDynamicResolution{"auto"};
};
namespace AmdPreSr::Foveation {
    struct Grid { UINT workWidth,workHeight; bool Active()const{return true;} };
    int Preset(int i){return i;}
    Grid MakeGrid(UINT w,UINT h,int){return {w/2,h/2};}
}
uint64_t GetTickCount64(){return 1000;}
std::atomic<uint64_t> lastContinuity217 {0};
struct Timer {uint64_t t;uint64_t load(){return t;}};
struct Backend {
    Monitor continuity; bool ready=true;
    bool CanKeepNetwork(void*){return ready;}
    void InvalidateHistory(){}
    void Invalidate(){}
};
struct Trial {
    Policy policy;
    Backend backend;
    UINT settlingWidth=1920,settlingHeight=1080,gateFormat=26, flags=2;
    uint64_t tick=0;
    bool afterUpscale=false,mochizuki=true,dynamicResolution=true,foveationFailed=false,
        foveationJitter=false,haveFlags=true,displayMotionDeclared=false;
    struct {API swapchainApi=API::DX12;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;} screen;
    struct {UINT Width=3840,Height=2160,Format=34,DepthOrArraySize=1;} motion,extent,surface;
    struct {bool motion=true,colour=true,frameReuseEligible=true;
        UINT width=0,height=0,motionWidth=0,motionHeight=0;
        float motionScaleX=-1,motionScaleY=1;} f;
    void *q=this,*chain=this; Params timing{};
    Timer neuralAt{997},neuralMsLast{4};
    uint64_t runSerial=0;
    Action call(UINT w=1920,UINT h=1080,bool retry=false,bool replacement=true) {
        ++runSerial;tick+=16667; auto* params=&timing;
        auto *b=&backend,*stabilizer=&backend;
        f.width=w; f.height=h;
        UINT renderWidth=w,renderHeight=h,gateWidth=w,gateHeight=h;
        Action continuity{};
        @GATE@
        assert(gateWidth==(continuity.keep?1920:w) && gateHeight==(continuity.keep?1080:h));
        const bool measured=true;
        if (retry) b->continuity={}; // PrepareFrame returned RetryNormal before an ordinary answer.
        lastContinuity217=0;
        @STATUS@
        assert(lastContinuity217.load()==(continuity.keep && !retry && replacement ? 1000u : 0u));
        return continuity;
    }
    void prime(){for(int i=0;i<42;++i)assert(!call().keep);}
    void high(){flags=0;displayMotionDeclared=true;f.motionWidth=2560;f.motionHeight=1440;}
};
int main(){
    unsigned seen=0;
    for(UINT mode=0;mode<5;mode++)for(UINT passes=1;passes<=4;passes++)for(UINT fast=0;fast<=4;fast++)
    for(bool fastMode:{false,true})for(bool reuse:{false,true})for(int warp=0;warp<=3;++warp)for(bool high:{false,true}){
        Trial t;
        if(high)t.high();
        t.policy.MochizukiFrameReuse.v=reuse;t.policy.MochizukiFrameReuseMode.v=mode;
        t.policy.MochizukiRenoPasses.v=passes;t.policy.MochizukiRenoFastMethod.v=fast;
        t.policy.NrFoveation.v=warp;t.policy.MochizukiRenoPassesMode.v=fastMode;
        t.prime();
        // All saved Fast method values now select a current-frame Interleaved pair.
        // No Frame Reuse stage may run underneath it, even on a unidirectional setting.
        const bool ok=!reuse||(fastMode ? (mode==1 || mode==2)
                                       : nr::frame_reuse::bridge_allows(mode,false,passes,false,false));
        if(fastMode) assert(!nr::frame_reuse::bridge_allows(mode,false,1,true,false));
        auto edge=t.call(1600,900);
        assert(edge.keep==ok && edge.reset==ok);
        if(ok){
            auto steady=t.call(1600,900); assert(steady.keep&&!steady.reset);
            auto back=t.call();assert(back.reset&&!back.keep);
        }
        ++seen;
    }
    for(bool reuse : {false, true}) {
        Trial retried;
        retried.policy.MochizukiFrameReuse.v=reuse;
        retried.policy.MochizukiRenoPassesMode.v=1;
        retried.prime();
        auto lost=retried;
        assert(retried.call(1600,900,true).keep);
        assert(lost.call(1600,900,false,false).keep);
        Trial switched;
        switched.policy.MochizukiFrameReuse.v=reuse;
        switched.prime();
        switched.policy.MochizukiRenoPassesMode.v=1;
        assert(!switched.call(1600,900).keep); // no timing history from normal passes
        Trial busy;
        busy.policy.MochizukiFrameReuse.v=reuse;
        busy.policy.MochizukiRenoPassesMode.v=1;
        busy.neuralMsLast.t=8; // reset runs both slots, 16 + margin cannot fit
        busy.prime();
        assert(!busy.call(1600,900).keep);
    }
    auto reject=[](auto change){
        Trial t;t.high();t.prime();change(t);assert(!t.call(1440,1080).keep);
        t=Trial{};t.high();change(t);t.prime();assert(!t.call(1920,810).keep);
    };
    reject([](Trial& t){t.haveFlags=false;});
    reject([](Trial& t){t.displayMotionDeclared=false;});
    reject([](Trial& t){t.motion.DepthOrArraySize=2;});
    reject([](Trial& t){t.extent.DepthOrArraySize=2;});
    reject([](Trial& t){t.f.motion=false;});
    reject([](Trial& t){t.motion.Width=2559;});
    reject([](Trial& t){t.motion.Height=1439;});
    reject([](Trial& t){t.motion.Format=1;});
    reject([](Trial& t){t.f.motionScaleX=std::numeric_limits<float>::infinity();});
    reject([](Trial& t){t.f.motionScaleY=NAN;});
    reject([](Trial& t){t.f.motionScaleY=0;});
    reject([](Trial& t){t.policy.MochizukiContinuity.v=false;});
    reject([](Trial& t){t.policy.MochizukiDynamicResolution.v="exact";});
    reject([](Trial& t){t.policy.NrPersonPartition.v=true;});
    workerReady=false;
    { Trial noWorker; noWorker.policy.NrPersonPartition.v=true; noWorker.high(); noWorker.prime();
      assert(noWorker.call(1440,1080).keep); }
    workerReady=true;
    reject([](Trial& t){t.backend.ready=false;});
    reject([](Trial& t){t.neuralAt.t=0;});
    reject([](Trial& t){t.screen.swapchainInteropApi=SwapchainInteropApi::Other;});
    reject([](Trial& t){t.screen.swapchainApi=API::Other;});
    reject([](Trial& t){t.f.frameReuseEligible=false;});
    reject([](Trial& t){t.afterUpscale=true;});
    for (UINT fmt : {28u,87u}) {
        Trial sdr; sdr.gateFormat=fmt;
        sdr.prime();
        auto hdr=sdr;
        hdr.flags|=NVSDK_NGX_DLSS_Feature_Flags_IsHDR;
        assert(!hdr.call(1920,810).keep);
        auto old=sdr;
        old.gateFormat=fmt==28 ? 87:28;
        assert(!old.call(1920,810).keep);
        assert(sdr.call(1920,810).keep);
    }
    for (UINT fmt : {0u,24u,27u,29u,88u,90u,91u}) {
        Trial unsupported;unsupported.gateFormat=fmt; unsupported.prime();
        assert(!unsupported.call(1920,810).keep);
    }
    for (bool useFsr : {false,true}) {
        Trial cap;cap.gateFormat=28;cap.policy.MochizukiRenoPassesMode.v=1;
        cap.prime();(useFsr ? cap.timing.fsr : cap.timing.ngx)=33.333f;
        for(int k=0;k<10;++k) {
            cap.tick+=16666;
            const auto result=cap.call(1920,810);
            assert(result.keep && result.reset==(k==0));
        }
    }
    Trial t;t.prime();t.high();assert(!t.call(1920,810).keep);
    Trial u;u.prime();assert(u.call(1440,1080).keep);
    Trial v;v.high();v.prime();v.f.motionHeight=1080;assert(v.call(1920,810).keep);
    std::printf("PASS bridge217: %u combinations, 20 rejection pairs, grid switch, horizontal and vertical\n",seen);
}
"""
with tempfile.TemporaryDirectory() as d:
    out = Path(d) / 'gate'
    cpp = cpp.replace('@GATE@', gate).replace('@STATUS@', status)
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-O2','-no-pie','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-I',base/'backend','-I',root/'third_party/mochizuki/windows/src/core',
                    '-xc++','-','-o',out],input=cpp,text=True,check=True)
    subprocess.run([out],check=True)
