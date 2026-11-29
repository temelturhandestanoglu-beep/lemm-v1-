"""Run native final-image ring timing and XeFG's actual SDK input selection with known Present waits."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
root = p.parse_args().repo
menu = (root/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
hook = (root/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
provider = (root/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
def between(src, start, end):
    begin=src.index(start)
    return src[begin:src.index(end,begin)]
timing = between(menu,'    // Frames without guides are not frame generation frames.', '    if (!usable && !cutOwner')
present_entry=hook[hook.index('HRESULT FGHooks::FGPresent('):]
gates = between(present_entry,'    auto* xefgOwner =','    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;')
selection = between(provider,'    auto frameRenderTime = XeFGPacing::RenderTimeMs();','    // Report what the provider')
# Compile the returned-Present branch before the worker wake and the actual hook return dispatch.
arrival = (between(menu,'void MenuOverlayDx::FrameGenerationPresent(bool returned)', '    const double returnedAt')+'}') if 'FrameGenerationPresent(bool returned)' in menu else ''
ret = between(hook[hook.index('    forwarding.End();',hook.index('    HRESULT result;\n    const auto presentStart')):],'    if (finalImage)','    if (gameQueue != nullptr)')
# The production return timestamp precedes capture and is valid only after a successful Present.
template = r"""
#include "tests/fg_lifecycle_boundary103.h"
#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include <algorithm>
#include <shared_mutex>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <thread>
#include <random>
using UINT64=unsigned long long;int S_OK=0;
struct Stamp { uint64_t identity=0,generation=0;bool operator==(const Stamp&)const=default; };
double clockMs=1;
namespace Util{double MillisecondsNow(){return clockMs;}}
namespace InputCommon{bool tv=false;bool tv_cadence_profile(){return tv;}}
namespace XeFGPacing {double estimate=0;double RenderTimeMs(){return estimate;}}
enum class FrameTimeSource{Input,Opti,Zero};
struct Config {struct{FrameTimeSource v=FrameTimeSource::Input;auto value_or_default(){return v;}} FTInput;
 static Config* Instance(){static Config c;return &c;}};
namespace FGOutput{constexpr int XeFG=1,DLSSG=2;}
namespace DlssNr::LegacyFrame{using SourceStamp=Stamp;}
struct State {double lastFGFrameTime=0;int activeFgOutput=FGOutput::XeFG;}state;
namespace MenuOverlayDx{void FrameGenerationPresent(bool);void FrameGenerationReturned(Stamp);void DiscardFrameGenerationTiming();}
std::atomic<double> _fgReturnedMs=0;
struct Provider {int frame=0;double _ftDelta[4]={};int fIndex=0;
 void StartNewFrame(){ fIndex=++frame%4; }
 void SetFrameTimeDelta(double delta){_ftDelta[fIndex]=delta;}
 double send(){struct{float frameRenderTime;}constData{};
 // @SELECT@
 return constData.frameRenderTime;}
};
// @STATE@
// @ARRIVAL@
void returned(bool finalImage,const Stamp& finalImageSource,bool finalImageOwned,int result){
    (void)finalImageSource;(void)finalImageOwned;(void)result;
    // @RETURN@
}
void prepare(Provider* fg,Stamp cutSource,bool fgEnabled=true,bool usable=true,bool dlssg=false) {
    (void)dlssg;(void)cutSource;
    // @RING@
}
namespace MenuOverlayDx {void DiscardFrameGenerationTiming();}
namespace Gate {
using HRESULT = int;
using UINT = unsigned;
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=-14;
// @MUTEX@
struct IDXGISwapChain{};using IDXGISwapChain1=IDXGISwapChain;
struct DXGI_PRESENT_PARAMETERS{};
constexpr unsigned DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8;
struct Feature{virtual ~Feature()=default;};
struct XeFG_Dx12:Feature{
 xefg::GenerationAccess access;auto GenerationAccess(){return &access;} xefg::PresentObservation observation;auto Observation(){return &observation;} bool PresentSafe(bool)const{return true;}
 struct PresentSource{bool match=false,foreign=false;explicit operator bool()const{return match;}};
 xefg::NativePresentKey SdkPresentKey(IDXGISwapChain*)const{return {};}
 bool IsSdkPresentEntry(IDXGISwapChain*,const PresentSource&,const xefg::NativePresentKey&)const{return false;}
 bool matches=true;PresentSource QualifyPresentSource(IDXGISwapChain*){return {matches,!matches};}
 OwnedMutex Mutex;void SkipPresentAdmission(){}
};
struct{struct SL {template<class T>void modernSkipPresent(T*){}} slFGInputs;bool isShuttingDown=false;int activeFgOutput=FGOutput::XeFG;Feature* currentFG=nullptr;IDXGISwapChain* currentFGSwapchain=nullptr;} state;
struct Config{struct{bool value_or_default()const{return true;}}FGUseMutexForSwapchain;};
int originalResult=0,forwards=0;
int o_FGSCPresent(IDXGISwapChain*,UINT,UINT){++forwards;return originalResult;}
int o_FGSCPresent1(IDXGISwapChain*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*){++forwards;return originalResult;}
// These timing cases select XeFG. A production routing error must fail instead
// of silently gaining a second, modeled DLSSG forwarding implementation.
template<class Forward> HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward){std::abort();}
int present(IDXGISwapChain* This, UINT SyncInterval,UINT Flags,const DXGI_PRESENT_PARAMETERS* pPresentParameters) {

 // @GATES@
 return 99; // normal full Present continues below the extracted block
}
}
int main(){
 int errors=0,warm=0,ordinary=0;double worst=0;
 auto check=[&](bool pass){if(!pass)++errors;};
 int serial=0;
 for(double work:{16.0,33.33,50.0,100.,200.}) for(double hold:{2.0,16.,40.,80.}){
    Stamp stamp{static_cast<unsigned>(++serial),1};Provider fg;
    for(int i=0;i<8;++i){
        state.lastFGFrameTime=work+hold;
        prepare(&fg,stamp);
        const double got=fg.send();
        if(i==0){check(std::abs(got-state.lastFGFrameTime)<.0001);++warm;}
        else{worst=std::max(worst,std::abs(got-work));check(std::abs(got-work)<.0001);++ordinary;}
        clockMs+=hold;returned(true,stamp,true,S_OK);clockMs+=work;
    }
 }
 // Failed/foreign/unstamped returns, a pause, and owner/generation replacement cannot supply a timing pair.
 int boundary=0;const Stamp source{1234,7},other{1235,7},resized{1234,8};
 for(int path=0;path<10;++path){
     Provider fg;state.lastFGFrameTime=71;
     returned(true,path==1?other:path==3?Stamp{}:source,path!=5,path==0?-1:path==6?1:path==7?0x087A0001:S_OK);
     clockMs+=path==4?1500:path==8?0:path==9?-1:25;
     // Poison the reused ring slot to catch retaining an earlier frame's fallback.
     fg._ftDelta[1]=200;
     prepare(&fg,path==2?resized:source);
     check(fg.send()==71);++boundary;
 }
 // A real source-thread handoff must not pair the new thread's source with the old thread's clock.
 returned(true,source,true,S_OK);clockMs+=25;
 std::thread otherThread([&]{Provider fg;state.lastFGFrameTime=71;prepare(&fg,source);check(fg.send()==71);});
 otherThread.join();++boundary;
 // A -> B -> A within 250 ms. Thread A's own older successful Present is no longer the preceding return.
 const Stamp hopping{808,2};Provider hops;state.lastFGFrameTime=87;
 returned(true,hopping,true,S_OK);clockMs+=17;
 std::thread moved([&]{
    prepare(&hops,hopping);check(hops.send()==87);
    clockMs+=23;returned(true,hopping,true,S_OK);
 });
 moved.join();clockMs+=15;prepare(&hops,hopping);check(hops.send()==87);++boundary;
 // Native early-forwarding routes: TEST leaves history alone; a foreign nonblocking call
 // cannot interrupt this stream. An owned nonblocking Present has no matched timing pair.
 {
     Gate::XeFG_Dx12 sdk;Gate::state.currentFG=&sdk;Gate::IDXGISwapChain chain;
     Gate::DXGI_PRESENT_PARAMETERS params;
     for(bool present1:{false,true})for(bool owned:{false,true})for(bool test:{false,true})
     for(bool wouldBlock:{false,true}){
         const Stamp sc{608,17};Provider fg;state.lastFGFrameTime=71;
         returned(true,sc,true,S_OK);clockMs+=15;
         Gate::originalResult=wouldBlock?-1:0;Gate::forwards=0;sdk.matches=owned;
         int result=Gate::present(&chain,0,test?Gate::DXGI_PRESENT_TEST:Gate::DXGI_PRESENT_DO_NOT_WAIT,
                                  present1?&params:nullptr);
         clockMs+=10;prepare(&fg,sc);
         check(result==Gate::originalResult && Gate::forwards==1);
         check(fg.send()==(owned && !test?71:25));++boundary;
     }
 }
 // Existing policy overrides and the provider's direct estimate still win.
 const Stamp same{66,1};
 auto control=[&](FrameTimeSource mode,bool tv,double estimate,double expected){
    Config::Instance()->FTInput.v=mode;InputCommon::tv=tv;XeFGPacing::estimate=estimate;
    Provider fg;state.lastFGFrameTime=85;returned(true,same,true,S_OK);clockMs+=25;
    prepare(&fg,same);check(fg.send()==expected);
 };
 control(FrameTimeSource::Input,true,0,0);control(FrameTimeSource::Opti,false,0,85);
 control(FrameTimeSource::Zero,false,0,0);control(FrameTimeSource::Input,false,10,10);
 // Four persistent OS threads take turns like a game that migrates Present. The oracle keeps exactly
 // the one preceding successful return, keyed by source/generation and thread, independently of the ring.
 InputCommon::tv=false;XeFGPacing::estimate=0;Config::Instance()->FTInput.v=FrameTimeSource::Input;
 constexpr int workers=4,trials=20000;
 std::array<std::atomic<int>,workers> requests{};
 std::atomic<int> done=0;std::array<std::thread,workers> threads;
 Provider live;Stamp current{9901,1},preceding{};int result=0,owner=-1;double prevAt=0,expected=0;
 bool owned=true;int stressFailures=0;
 for(int w=0;w<workers;++w)threads[w]=std::thread([&,w]{
     int last=0;
     for(;;){
         requests[w].wait(last);
         const int serial=requests[w].load();
         if(serial<0)return;
         prepare(&live,current);if(std::abs(live.send()-expected)>.0001)++stressFailures;
         clockMs+=17;
         returned(true,current,owned,result);
         last=serial;done.store(serial);done.notify_one();
     }
 });
 std::mt19937 random(1592026);int matched=0;
 for(int i=1;i<=trials;++i){
     int w=i==1?0:random()%5<3?owner:static_cast<int>(random()%workers);
     if(random()%99==0)++current.generation;
     if(random()%817==0){++current.identity;current.generation=1;}
     const int dt=random()%105==0?400:static_cast<int>(random()%201);
     clockMs+=dt;result=random()%47==0?1:random()%71==0?-1:S_OK;owned=random()%83!=0;
     state.lastFGFrameTime=255.75;
     bool pair=w==owner && preceding==current && clockMs>prevAt && clockMs-prevAt<=250;
     expected=pair?clockMs-prevAt:state.lastFGFrameTime;matched+=pair;
     requests[w].store(i);requests[w].notify_one();done.wait(i-1);
     owner=w;preceding=(result==S_OK && owned)?current:Stamp{};prevAt=clockMs;
 }
 for(auto& request:requests){request.store(-1);request.notify_one();}
 for(auto& t:threads)t.join();
 errors+=stressFailures;
 std::printf("input timing matched checks=%d warm=%d boundary=%d policy_controls=4 peak_error_ms=%.3f failures=%d\n",
             ordinary,warm,boundary,worst,errors);
 std::printf("OS thread stress: calls=%d workers=%d matched_pairs=%d fallback_pairs=%d errors=%d\n",
             trials,workers,matched,trials-matched,stressFailures);
 return errors!=0;
}
"""
# Source-owned timing state, if present in the production revision under test.
state = between(menu,'struct NativeFrameReturn','void MenuOverlayDx::FrameGenerationPresent(') if 'struct NativeFrameReturn' in menu else ''
unit = template.replace('// @STATE@',state).replace('// @SELECT@',selection).replace('// @ARRIVAL@',arrival)
unit = unit.replace('// @RETURN@',ret).replace('// @RING@',timing).replace('// @GATES@',gates)
mutex=(root/'OptiScaler/OwnedMutex.h').read_text()
unit=unit.replace('// @MUTEX@', '#define LOG_WARN(...)\n'+mutex[mutex.index('class OwnedMutex'):])
with tempfile.TemporaryDirectory() as t:
    f=Path(t)/'timing.cpp';f.write_text(unit);exe=f.with_suffix('')
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++20','-O2','-Wall','-Werror',
                    '-include',str(Path(__file__).resolve().parents[1]/'OptiScaler/diagnostics/HostProgress.h'),
                    '-fsanitize=undefined','-fno-sanitize-recover=all','-pthread','-I',str(root),str(f),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
