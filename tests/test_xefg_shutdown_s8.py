#!/usr/bin/env python3
"""S8: production XeFG cleanup must not acknowledge Off/Destroy that never succeeded.

Breaks caught: clearing alias/resources after failed disable; local inactive used
as proof of SDK Off; releasing resources before failed/skipped Destroy; false
same-label retirement; reentrant Shutdown. Full production method bodies run with
real vendored XeFG result definitions and OwnedMutex. Windows/SDK/graphics resource
operations are boundary doubles. Not a real SDK, Windows/GPU or game test.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
p.add_argument('--out',type=Path,required=True)
p.add_argument('--source',type=Path)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
src=(a.source or a.repo/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
def extract(signature):
    start=src.index(signature); end=src.index('{',start)+1; depth=1
    while depth:
        depth+=(src[end]=='{')-(src[end]=='}');end+=1
    return src[start:end]
signatures=['void XeFG_Dx12::Deactivate()', 'void XeFG_Dx12::DestroyFGContext()',
 'bool XeFG_Dx12::DestroySwapchainContext()', 'bool XeFG_Dx12::Shutdown()',
 'bool XeFG_Dx12::ReleaseSwapchain(', 'void XeFG_Dx12::EvaluateStateUnderLock(']
if 'bool XeFG_Dx12::TryDeactivate()' in src:signatures.insert(0,'bool XeFG_Dx12::TryDeactivate()')
if 'xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(' in src: signatures.insert(0,'xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(')
bodies='\n'.join(extract(s) for s in signatures)
owned=(a.repo/'OptiScaler/OwnedMutex.h').read_text().replace('#pragma once','').replace('#include "SysUtils.h"','')
header=r'''
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <functional>
#include <future>
#include <iostream>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <vector>
#include <xefg_swapchain.h>
#define LOG_DEBUG(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define FAILED(x) ((x)<0)
using HWND=void*;using UINT=unsigned;
struct ScopedSkipSpoofingGlobal{};
template<class T>struct Option {T value{};T value_or_default()const{return value;}};
struct Config {bool enabled=false;bool IsFGEnabled(){return enabled;}Option<bool> DlssNrPresent,FGUseMutexForSwapchain{true};static Config* Instance(){static Config c;return &c;}};
enum class SwapchainInteropApi{None,Dx9wDx12};
enum class FGInput{Upscaler,ForceXeLL,Other};
class XeFG_Dx12;
struct SlInputs103 {void modernRetireContext(XeFG_Dx12*,uint64_t);};
struct State {SlInputs103 slFGInputs;FGInput activeFgInput=FGInput::Upscaler;bool fgChanged=false,scChanged=false,clearCapturedHudlesses=false;bool isShuttingDown=false;void* currentFGSwapchain=nullptr;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;static State& Instance(){static State s;return s;}};
struct ID3D12Device{};struct FG_Constants{unsigned flags=0;};
namespace FG_Flags{constexpr unsigned InfiniteDepth=1;}
namespace std{template<class... A>string format(const char*,A&&...){return {};}}
namespace magic_enum{template<class T>const char* enum_name(T){return "fixture";}}
namespace LegacyLatency{bool CheckTimelineOwner(){return true;}}
namespace xefg_diag{std::string lastState;double lastStateMs=0;unsigned stateLines=0;bool Due(std::string&,const std::string&,double&,unsigned&){return false;}}
std::vector<std::string> events;
int acknowledgedDestroys=0,inputRetirements=0;
int disables=0,destroys=0,uiSubmits=0,releases=0,xellReleases=0,menuCleanups=0,copiesReleased=0,hudResets=0,targetUpdates=0;
bool sdkEnabled=true,uiSucceeds=true,enableAvailable=true,destroyAvailable=true;
xefg_swapchain_result_t offResult=XEFG_SWAPCHAIN_RESULT_SUCCESS,destroyResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;
std::function<void()> insideOff,insideDestroy;
namespace XeFGProxy {
bool InitXeFG(){return true;}
xefg_swapchain_result_t Enabled(xefg_swapchain_handle_t c,uint32_t on){
 if(!c || on){std::cerr<<"bad disable arguments\n";std::abort();}
 ++disables;events.push_back("off");if(insideOff)insideOff();
 if(offResult==XEFG_SWAPCHAIN_RESULT_SUCCESS)sdkEnabled=false;return offResult;
}
auto SetEnabled()->decltype(&Enabled){return enableAvailable?&Enabled:nullptr;}
xefg_swapchain_result_t DestroyImpl(xefg_swapchain_handle_t c){
 if(!c){std::cerr<<"null destroy\n";std::abort();}
 using namespace Lemmylevni::Diagnostics::Stage103;
 const auto timing=Read(Kind::ProviderDestroy);
 if(timing.phase!=Phase::Running || timing.hasResult || timing.owner!=reinterpret_cast<std::uintptr_t>(c))std::abort();
 ++destroys;events.push_back("destroy");if(insideDestroy)insideDestroy();if(destroyResult>=0)++acknowledgedDestroys;return destroyResult;
}
auto Destroy()->decltype(&DestroyImpl){return destroyAvailable?&DestroyImpl:nullptr;}
}
namespace InputCommon {void release_xefg_xell(){++xellReleases;events.push_back("xell-release");}}
namespace MenuOverlayDx {int CleanupRenderTarget(bool,void*){++menuCleanups;events.push_back("menu");return 0;}}
'''
fixture=r'''
namespace Hudfix_Dx12 {void ResetCounters(){++hudResets;}}
namespace Hudfix_Dx11 {void ResetCounters(){++hudResets;}}
class XeFG_Dx12 {public:
 xefg_swapchain_handle_t _swapChainContext=reinterpret_cast<xefg_swapchain_handle_t>(0x1234),_fgContext=_swapChainContext;
 std::atomic<bool> _destroyCallInProgress{false};bool _swapchainDestroyUncertain=false;bool _swapChainContextReady=true,_xefgXellAcquired=true,_isActive=true,_waitingNewFrameData=false,_generationOff=false;
 uint64_t _sdkContextGeneration=9;
 int _framesToInterpolate=3;
 void* _swapChain=reinterpret_cast<void*>(0x2345);HWND _hwnd=reinterpret_cast<void*>(0x3456);
 std::atomic<bool> _shutdownInProgress{false};
 OwnedMutex Mutex;
 bool _infiniteDepth=false,_interpolationFailed=false,_admissionFailed=false;
 unsigned long long _frameCount=1,_targetFrame=1;
 std::optional<int> _depthInvert{123};
 bool paused=false;bool IsActive(){return _isActive||_waitingNewFrameData;}bool IsPaused(){return paused;}
 void CreateContext(ID3D12Device*,FG_Constants&){std::abort();}void Activate(){std::abort();}
 void UpdateTarget(){++targetUpdates;paused=true;}void ReleaseResourceCopies(){++copiesReleased;events.push_back("copies-release");}
 // Adapter querying is exercised independently by the XeFG memory fixture.
 void ObserveMemoryBudget(ID3D12Device*){}
 // Admission retries are covered with the real provider bodies in test_xefg_admission_recovery1172.py.
 bool TryRecoverAdmission(){return false;}
 void EvaluateStateUnderLock(ID3D12Device*,FG_Constants&);
 int GetIndex(){return 2;}
 bool SubmitUICommandList(UINT index){if(index!=2)std::abort();++uiSubmits;events.push_back("ui-submit");return uiSucceeds;}
 void ReleaseObjects(){++releases;events.push_back("objects-release");}
 void ResetPresentState(){events.push_back("reset-present");}
 void ClearPublishedContext(){events.push_back("reset-publication");}
 enum class SdkGeneration { Off, On, LatencyOnly, Uncertain }; std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::Off};
    xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess; xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
    bool TryDeactivate();void Deactivate();void DestroyFGContext();bool DestroySwapchainContext();bool Shutdown();bool ReleaseSwapchain(HWND);
};
int failures=0;
void expect(bool v,const char* reason){if(!v){++failures;std::cerr<<"FAIL "<<reason<<'\n';}}
bool before(const char* a,const char* b){auto ia=std::find(events.begin(),events.end(),a),ib=std::find(events.begin(),events.end(),b);return ia!=events.end()&&ib!=events.end()&&ia<ib;}
void SlInputs103::modernRetireContext(XeFG_Dx12* fg,uint64_t generation){
 expect(fg && fg->_swapChainContext && generation==fg->_sdkContextGeneration && generation==9,"input retire uses exact live acknowledged context generation");
 expect(destroyResult>=0 && acknowledgedDestroys>inputRetirements,"input retire follows successful vendor destroy only");
 ++inputRetirements;events.push_back("input-retire");
}
'''
driver=r'''
int main(int argc,char**argv){
 if(argc!=2)return 2;const std::string m=argv[1];XeFG_Dx12 fg;
 const auto ctx=fg._swapChainContext;State::Instance().currentFGSwapchain=fg._swapChain;
 const auto error=XEFG_SWAPCHAIN_RESULT_ERROR_INVALID_ARGUMENT;
 if(m=="destroy-timing" || m=="destroy-throw"){
  using namespace Lemmylevni::Diagnostics::Stage103;
  insideDestroy=[&]{if(m=="destroy-throw")throw 9;std::this_thread::sleep_for(std::chrono::milliseconds(3));};
  bool threw=false;try{expect(fg.DestroySwapchainContext(),"measured destroy returned successfully");}catch(int){threw=true;}
  const auto timing=Read(Kind::ProviderDestroy);
  if(m=="destroy-throw")expect(threw && timing.phase==Phase::Exception && !timing.hasResult && fg._swapChainContext==ctx,
                             "throwing vendor call preserves unknown result and live context");
  else expect(!threw && timing.phase==Phase::Returned && timing.success && timing.hasResult && timing.durationMs>=1,
              "actual destroy duration and return are observed");
 }else if(m=="off-is-not-teardown"){
  fg.Deactivate();expect(!fg._isActive&&!sdkEnabled,"successful pause disables interpolation");
  expect(fg._swapChainContext==ctx&&fg._fgContext==ctx,"pause retains both context roles");
  expect(destroys==0&&xellReleases==0&&releases==0,"pause does not destroy SDK or local resources");
 }else if(m=="pause-retry"){
  offResult=error;fg.Deactivate();expect(fg._isActive&&sdkEnabled,"failed pause is not recorded as inactive");
  offResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;fg.Deactivate();expect(disables==2&&!fg._isActive,"later pause retries and accepts success");
 }else if(m=="idle-pause-no-repeat"){
  fg._isActive=false;fg.Deactivate();expect(disables==0&&uiSubmits==0,"inactive public pause preserves prior hot path");
 }else if(m=="destroy-fg-failed-off"||m=="destroy-fg-ui-failed"||m=="destroy-fg-missing-setter"){
  if(m=="destroy-fg-failed-off")offResult=error;
  if(m=="destroy-fg-ui-failed")uiSucceeds=false;
  if(m=="destroy-fg-missing-setter")enableAvailable=false;
  fg.DestroyFGContext();expect(fg._fgContext==ctx&&fg._swapChainContext==ctx,"failed pause retains FG and SDK context");
  expect(releases==0&&destroys==0&&xellReleases==0,"failed pause cannot release resources");
 }else if(m=="destroy-fg-inactive"||m=="destroy-fg-waiting"){
  fg._isActive=false;fg._waitingNewFrameData=m=="destroy-fg-waiting";
  fg.DestroyFGContext();expect(disables==1&&!sdkEnabled,"local inactive is not proof of SDK off");
  expect(!fg._fgContext&&fg._swapChainContext==ctx,"FG cleanup does not retire proxy context");
  expect(!fg._waitingNewFrameData,"completed FG cleanup clears pending reactivation");
  expect(releases==1&&destroys==0&&xellReleases==0,"FG-only cleanup releases local objects once");
 }else if(m=="destroy-fg-success"){
  fg.DestroyFGContext();expect(!fg._fgContext&&fg._swapChainContext==ctx,"FG-only success retains proxy");
  expect(releases==1&&before("off","objects-release"),"FG-only cleanup follows disable acknowledgement");
 }else if(m=="shutdown-skip"||m=="release-skip"||m=="destroy-skip"){
  State::Instance().isShuttingDown=true;
  bool ok=m=="shutdown-skip"?fg.Shutdown():m=="release-skip"?fg.ReleaseSwapchain(fg._hwnd):fg.DestroySwapchainContext();
  expect(!ok,"skipped SDK destruction is not teardown success");
  expect(fg._swapChainContext==ctx&&fg._fgContext==ctx,"skip retains context ownership");
  expect(destroys==0&&releases==0&&xellReleases==0,"skip does not release dependent objects");
 }else if(m=="shutdown-failed-off"||m=="release-failed-off"){
  offResult=error;bool ok=m=="shutdown-failed-off"?fg.Shutdown():fg.ReleaseSwapchain(fg._hwnd);
  expect(!ok,"failed disable rejects full retirement");expect(destroys==0&&releases==0&&xellReleases==0,"failed off retains dependencies");
  expect(fg._fgContext==ctx&&fg._swapChainContext==ctx,"failed full retirement retains aliases");
 }else if(m=="shutdown-failed-destroy"||m=="release-failed-destroy"||m=="destroy-failed"){
  destroyResult=error;bool ok=m=="shutdown-failed-destroy"?fg.Shutdown():m=="release-failed-destroy"?fg.ReleaseSwapchain(fg._hwnd):fg.DestroySwapchainContext();
  expect(!ok&&fg._swapChainContext==ctx,"Destroy error is propagated and handle retained");
  expect(fg._fgContext==ctx&&releases==0&&xellReleases==0,"Destroy failure retains dependent resources");
 }else if(m=="shutdown-success"||m=="release-success"||m=="shutdown-inactive"){
  if(m=="shutdown-inactive")fg._isActive=false;
  bool ok=m=="release-success"?fg.ReleaseSwapchain(fg._hwnd):fg.Shutdown();
  expect(ok&&!fg._fgContext&&!fg._swapChainContext,"successful teardown removes both context roles");
  expect(disables==1&&destroys==1&&xellReleases==1&&releases==1,"full teardown performs each owned cleanup once");
  expect(before("off","destroy")&&before("destroy","objects-release")&&before("destroy","xell-release"),"SDK destruction precedes final dependent cleanup");
  expect(!fg._isActive&&!fg._waitingNewFrameData,"successful teardown clears activity");
 }else if(m=="shutdown-retry"){
  destroyResult=error;expect(!fg.Shutdown(),"first retirement fails");
  expect(releases==0&&xellReleases==0&&fg._fgContext==ctx,"retry retains original ownership");
  destroyResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;expect(fg.Shutdown(),"later successful destruction recovers");
  expect(destroys==2&&xellReleases==1&&releases==1&&!fg._fgContext,"retry does not double release");
 }else if(m=="partial-startup"){
  fg._fgContext=nullptr;fg._swapChain=nullptr;fg._isActive=false;fg._swapChainContextReady=false;
  expect(fg.Shutdown(),"partially initialized context can be retired");
  expect(disables==0&&destroys==1&&xellReleases==1,"no SetEnabled on uninitialized proxy");
 }else if(m=="no-context"){
  fg._swapChainContext=fg._fgContext=nullptr;fg._swapChain=nullptr;fg._isActive=false;
  expect(fg.Shutdown(),"empty shutdown succeeds");
  expect(disables==0&&destroys==0&&xellReleases==0,"empty shutdown does not invent SDK operations");
 }else if(m=="missing-destroy"){
  destroyAvailable=false;expect(!fg.Shutdown(),"missing Destroy entry rejects retirement");
  expect(fg._swapChainContext==ctx&&fg._fgContext==ctx&&releases==0&&xellReleases==0,"missing Destroy retains ownership");
 }else if(m=="invalid-window"){
  expect(!fg.ReleaseSwapchain(reinterpret_cast<void*>(0x99)),"unrelated HWND cannot release");
  expect(disables==0&&destroys==0&&releases==0,"unrelated HWND has no cleanup side effects");
 }else if(m=="nested-release-1"||m=="nested-release-other"){
  const unsigned label=m=="nested-release-1"?1:555;fg.Mutex.lock(label);
  expect(!fg.ReleaseSwapchain(fg._hwnd),"nested call cannot acknowledge incomplete retirement");
  expect(fg.Mutex.isOwnedByCurrentThread()&&fg.Mutex.getOwner()==label,"nested call preserves outer ownership");
  expect(destroys==0&&releases==0,"nested call does not begin destruction");fg.Mutex.unlockThis(label);
 }else if(m=="foreign-label-1"){
  fg.Mutex.lock(1);std::atomic<bool> entered{false};
  auto task=std::async(std::launch::async,[&]{entered=true;return fg.ReleaseSwapchain(fg._hwnd);});
  while(!entered.load())std::this_thread::yield();
  const bool premature=task.wait_for(std::chrono::milliseconds(50))==std::future_status::ready;
  fg.Mutex.unlockThis(1);const bool ok=task.get();
  expect(!premature,"foreign same label cannot return unperformed success");
  expect(ok&&destroys==1&&!fg._swapChainContext,"foreign release waits then performs teardown");
 }else if(m=="reentry-off"||m=="reentry-destroy"){
  bool called=false,nested=true;
  auto action=[&]{if(called)return;called=true;nested=fg.Shutdown();};
  if(m=="reentry-off")insideOff=action;else insideDestroy=action;
  const bool ok=fg.Shutdown();expect(called&&!nested,"synchronous nested shutdown cannot acknowledge or destroy twice");
  expect(ok&&destroys==1&&releases==1&&xellReleases==1,"outer shutdown owns sole final cleanup");
 }else if(m=="evaluate-failed-off"||m=="evaluate-ui-failed"||m=="evaluate-waiting-off"){
  auto& state=State::Instance();state.fgChanged=state.scChanged=true;
  fg._isActive=m!="evaluate-waiting-off";fg._waitingNewFrameData=m=="evaluate-waiting-off";
  if(m=="evaluate-ui-failed")uiSucceeds=false;else offResult=error;
  ID3D12Device device;FG_Constants c{};fg.EvaluateStateUnderLock(&device,c);
  expect(copiesReleased==0&&fg._depthInvert.has_value(),"failed pause retains input buffers and depth helper");
  expect(state.fgChanged&&state.scChanged&&!state.clearCapturedHudlesses&&hudResets==0,"failed pause preserves pending changes for retry");
  uiSucceeds=true;offResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;fg.EvaluateStateUnderLock(&device,c);
  expect(copiesReleased==1&&!fg._depthInvert&&state.clearCapturedHudlesses,"later off acknowledgement permits disabled-path cleanup");
  expect(!state.fgChanged&&!state.scChanged&&!fg.IsActive(),"successful retry completes pending state transition");
 }else if(m=="evaluate-enabled-off-failed"||m=="evaluate-enabled-ui-failed"||m=="evaluate-enabled-cleanup-failed"||m=="evaluate-enabled-flags-only"||m=="evaluate-enabled-waiting"){
  Config::Instance()->enabled=true;auto& state=State::Instance();state.fgChanged=true;state.scChanged=m!="evaluate-enabled-flags-only";
  fg._isActive=m!="evaluate-enabled-cleanup-failed"&&m!="evaluate-enabled-waiting";
  fg._waitingNewFrameData=m=="evaluate-enabled-waiting";
  if(m=="evaluate-enabled-ui-failed")uiSucceeds=false;else offResult=error;
  ID3D12Device device;FG_Constants c{};fg.EvaluateStateUnderLock(&device,c);
  expect(state.fgChanged&&state.scChanged==(m!="evaluate-enabled-flags-only"),"failed reconfiguration preserves pending change flags");
  expect(fg._fgContext==ctx&&releases==0&&copiesReleased==0,"failed reconfiguration retains FG resources");
  offResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;uiSucceeds=true;fg.EvaluateStateUnderLock(&device,c);
  expect(!state.fgChanged&&!state.scChanged,"successful retry consumes pending configuration only then");
  if(m=="evaluate-enabled-flags-only")expect(fg._fgContext==ctx&&releases==0,"non-swapchain change only pauses FG");
  else expect(!fg._fgContext&&fg._swapChainContext==ctx&&releases==1,"swapchain-change retry completes FG-only cleanup");
 }else if(m=="evaluate-already-idle"){
  fg._isActive=false;sdkEnabled=false;ID3D12Device device;FG_Constants c{};fg.EvaluateStateUnderLock(&device,c);
  expect(disables==0&&copiesReleased==1&&!fg._depthInvert,"idle frame retains established no-repeat behavior");
 }else if(m=="release-failed-unlocks"){
  offResult=error;expect(!fg.ReleaseSwapchain(fg._hwnd),"release propagates failed off");
  expect(fg.Mutex.getOwner()==0&&!fg.Mutex.isOwnedByCurrentThread(),"owned release mutex leaves on failure");
  offResult=XEFG_SWAPCHAIN_RESULT_SUCCESS;expect(fg.ReleaseSwapchain(fg._hwnd),"same owner can retry without deadlock");
 }else if(m=="reentry-release-off"||m=="reentry-release-destroy"){
  bool called=false,nested=true;auto action=[&]{if(called)return;called=true;nested=fg.ReleaseSwapchain(fg._hwnd);};
  if(m=="reentry-release-off")insideOff=action;else insideDestroy=action;
  expect(fg.ReleaseSwapchain(fg._hwnd)&&called&&!nested,"nested release refuses unperformed completion");
  expect(destroys==1&&releases==1&&fg.Mutex.getOwner()==0,"outer release owns cleanup and unlocks");
 }else if(m=="destroy-fg-no-context"){
  fg._swapChainContext=fg._fgContext=nullptr;fg._swapChain=nullptr;fg.DestroyFGContext();
  expect(!fg._isActive&&disables==0&&destroys==0&&releases==1,"absent SDK still allows local cleanup");
 }else if(m=="mutex-disabled"){
  Config::Instance()->FGUseMutexForSwapchain.value=false;expect(fg.ReleaseSwapchain(fg._hwnd),"explicit no-mutex configuration still works");
  expect(fg.Mutex.getOwner()==0&&destroys==1,"no-mutex path does not acquire ownership");
 }else return 2;
 {
  using namespace Lemmylevni::Diagnostics::Stage103;
  const auto timing=Read(Kind::ProviderDestroy);const auto stats=Statistics(Kind::ProviderDestroy);
  expect(stats.entered==static_cast<unsigned>(destroys),"timing counts actual vendor entry only");
  if(!destroys)expect(timing.phase==Phase::Unseen,"skipped SDK destroy does not invent a duration or result");
  else if(m!="destroy-throw")expect(timing.phase==Phase::Returned && timing.hasResult &&
      timing.result==static_cast<std::uint32_t>(destroyResult) && timing.success==(destroyResult>=0),"native destroy result retained");
 }
 expect(inputRetirements==acknowledgedDestroys,"each successful SDK destroy retires exactly its pending input context");
 if(inputRetirements)expect(before("destroy","input-retire")&&before("input-retire","reset-publication"),"input retire occurs after SDK acknowledgement before context publication clears");
 std::cout<<m<<" failures="<<failures<<'\n';return failures?1:0;
}
'''
unit=a.out/'xefg_shutdown.cpp'; exe=a.out/'xefg_shutdown'
unit.write_text(header+owned+fixture+bodies+driver)
compile_cmd=['c++','-include',str(a.repo/'tests/host_progress_boundary_stub.h'),'-include',str(a.repo/'OptiScaler/framegen/xefg/XeFGPresentObservation.h'), '-include', str(a.repo/'OptiScaler/framegen/xefg/XeFGCutContinuity.h'), '-include', str(a.repo/'OptiScaler/misc/StageTiming103.h'),'-std=c++20','-O1','-g','-pthread','-fsanitize=address,undefined','-fno-sanitize-recover=all',
 '-I'+str(a.repo/'external/xess/inc/xess_fg'),str(unit),'-o',str(exe)]
cases=['destroy-timing','destroy-throw','off-is-not-teardown','pause-retry','idle-pause-no-repeat','destroy-fg-failed-off','destroy-fg-ui-failed','destroy-fg-missing-setter',
 'destroy-fg-inactive','destroy-fg-waiting','destroy-fg-success','shutdown-skip','release-skip','destroy-skip',
 'shutdown-failed-off','release-failed-off','shutdown-failed-destroy','release-failed-destroy','destroy-failed',
 'shutdown-success','release-success','shutdown-inactive','shutdown-retry','partial-startup','no-context','missing-destroy',
 'invalid-window','nested-release-1','nested-release-other','foreign-label-1','reentry-off','reentry-destroy','mutex-disabled','evaluate-failed-off','evaluate-ui-failed','evaluate-waiting-off','evaluate-already-idle',
 'release-failed-unlocks','reentry-release-off','reentry-release-destroy','destroy-fg-no-context',
 'evaluate-enabled-off-failed','evaluate-enabled-ui-failed','evaluate-enabled-cleanup-failed','evaluate-enabled-flags-only','evaluate-enabled-waiting']
records=[]
for name,cmd in [('compile',compile_cmd)]+[(c,[str(exe),c]) for c in cases]:
    try:
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=45 if name=='compile' else 4)
        code=r.returncode; log=r.stdout+r.stderr
    except subprocess.TimeoutExpired as e:
        code=124;log='TIMEOUT\n'+(e.stdout or b'').decode()+(e.stderr or b'').decode()
    (a.out/(name+'.log')).write_text(log)
    records.append(dict(name=name,command=cmd,exit_code=code));print(name,code,flush=True)
    if name=='compile' and code:print(log[-4500:],flush=True);break
result=dict(records=records,cases=len(cases),passed=sum(r['exit_code']==0 for r in records if r['name']!='compile'),
    body_sha256=hashlib.sha256(bodies.encode()).hexdigest(),source_sha256=hashlib.sha256(src.encode()).hexdigest(),
    native_windows=False,real_sdk=False,gpu=False)
(a.out/'results.json').write_text(json.dumps(result,indent=2))
raise SystemExit(int(any(r['exit_code'] for r in records)))
