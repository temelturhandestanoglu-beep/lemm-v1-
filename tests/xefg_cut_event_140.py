"""Native production cut/continuity helpers and extracted callback seams."""
from pathlib import Path
import subprocess, tempfile, sys
ROOT=Path(__file__).resolve().parents[1]
def function(src,sig):
 a=src.index(sig); b=src.index('{',a); n=1; e=b+1
 while n:
  n+=(src[e]=='{')-(src[e]=='}'); e+=1
 return src[a:e]
def run(code):
 with tempfile.TemporaryDirectory() as d:
  p=Path(d); (p/'test.cpp').write_text(code)
  subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-I',str(ROOT),
                  '-include',str(ROOT/'tests/present_progress_fixture.h'),
                  str(p/'test.cpp'),'-o',str(p/'test')],check=True)
  subprocess.run([str(p/'test')],check=True,timeout=20)
if '--baseline' in sys.argv:
 s=subprocess.check_output(['git','show','30c6e9f456767a0bffc17e7bbef61fc3ba63231e:OptiScaler/menu/menu_overlay_dx.cpp'],cwd=ROOT,text=True)
 line=next(l for l in s.splitlines() if 'SetReset(lowConfidence' in l)
 run('#include <cassert>\nstruct FG{bool reset=false;void SetReset(bool r){reset=r;}};int main(){FG object;auto* fg=&object;bool lowConfidence=true;struct{bool reset=true;}guides;'+line+'assert(object.reset && "current scene cut must reset even when guide safety reports low confidence");}')
else:
 run((ROOT/'tests/xefg_cut_event_140.cpp').read_text())
 print('PASS A-K, current bit, F5 dedup, exact acknowledgement, source gaps')
if '--baseline' not in sys.argv:
 src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
 bodies='\n'.join(function(src,n) for n in ['std::uint64_t XeFG_Dx12::BeginFinalImageSource(', 'bool XeFG_Dx12::PrepareFinalImageReset(', 'void XeFG_Dx12::AcknowledgeFinalImage('])
 commit_start=src.index('    const bool committed = xefg::CommitPresentTags')
 commit=src[commit_start:src.index('    LOG_DEBUG("Result: Ok")',commit_start)]
 run(r'''#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include <cassert>
#include <initializer_list>
using HRESULT=long;
struct Constants{bool resetHistory=false;};
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
namespace XeFGProxy{
 int failingCall=0;
 auto TagFrameConstants(){return [](void*,unsigned,const Constants*){return failingCall==2?-1:0;};}
 auto SetPresentId(){return [](void*,unsigned){return failingCall==3?-1:0;};}
}
struct XeFG_Dx12 {
 xefg::CutContinuity _finalImageContinuity;uintptr_t _presentOwnerIdentity=11;uint64_t _admissionEpoch=7,serial=1;
 xefg::FrameKey _preparedFrame{};bool _presentPrepared=false;
 enum class SdkGeneration{Off,On};SdkGeneration _sdkGeneration=SdkGeneration::On;
 xefg::SlotAdmission _admissionSlots[4]{};void* _swapChainContext=nullptr;
 void NoteSdkIdAttempt(unsigned){}
 struct PresentSource{uintptr_t owner=0;uint64_t epoch=0;explicit operator bool()const{return owner && epoch;}};
 struct PresentTicket{xefg::FrameKey frame{};uintptr_t sourceOwner=0;bool prepared=false;};
 uint64_t FrameCount()const{return serial;}
 uint64_t BeginFinalImageSource(const PresentSource&,DlssNr::LegacyFrame::SourceStamp);
 bool PrepareFinalImageReset(const xefg::FrameKey&,xefg::SourceFrame,const xefg::SceneCutEvidence&);
 void AcknowledgeFinalImage(const PresentTicket&,HRESULT,bool);
 bool Commit(xefg::FrameKey key,bool resetHistory){
  const auto frameId=key.sdkId;const auto fIndex=key.ringIndex;const Constants constData{resetHistory};
  const auto tagBackbuffer=[] {return XeFGProxy::failingCall!=1;};
'''+commit+r'''
  return true;
 }
};
'''+bodies+r'''
int main(){XeFG_Dx12 f;unsigned originals=0;bool expected=false;
 for(long result:{0L,0x087a0001L,-1L,0L,0L}){
  auto seq=f.BeginFinalImageSource({11,7},{22,33});assert(seq==f.serial);
  xefg::FrameKey key{7,f.serial,unsigned(f.serial%4),unsigned(f.serial)};
  xefg::SceneCutEvidence cut{};if(f.serial==2)cut={{22,33},44,2};
  bool reset=f.PrepareFinalImageReset(key,{11,{22,33},44,seq,f.serial},cut);
  expected=f.serial>=2 && f.serial<=4;assert(reset==expected);
  f._preparedFrame=key;f._presentPrepared=true;
  XeFG_Dx12::PresentTicket ticket{key,11,true};
  ++originals;const HRESULT originalResult=result; // original sink, no SDK count/query precondition
  f.AcknowledgeFinalImage(ticket,originalResult,false);assert(originalResult==result);++f.serial;
 }
 assert(originals==5);
 auto seq=f.BeginFinalImageSource({11,7},{22,33});xefg::FrameKey old{7,6,2,6};
 assert(f.PrepareFinalImageReset(old,{11,{22,33},44,seq,6},{{22,33},44,6}));
 f._preparedFrame=old;f._presentPrepared=true;XeFG_Dx12::PresentTicket late{old,11,true};
 f._admissionEpoch=8;f._preparedFrame={8,6,2,6};
 f.AcknowledgeFinalImage(late,0,false);
 seq=f.BeginFinalImageSource({11,8},{22,33});
 assert(f.PrepareFinalImageReset({8,6,2,6},{11,{22,33},44,seq,7},{}));
 assert(f.BeginFinalImageSource({99,8},{22,33})==0);

 // Exercise the production tag commit and exact outer receipt as one sequence.
 for(unsigned mode=0;mode<11;++mode){
  XeFG_Dx12 p;
  auto seq=p.BeginFinalImageSource({11,7},{22,33});
  const xefg::FrameKey seed{7,1,1,1};
  assert(p.PrepareFinalImageReset(seed,{11,{22,33},44,seq,101,0,xefg::GuideQuality::Unreliable},{}));
  XeFGProxy::failingCall=mode<4?int(mode):0;
  if(mode==5)p._sdkGeneration=XeFG_Dx12::SdkGeneration::Off;
  assert(p.Commit(seed,mode!=4)==(mode<1 || mode>3));
  if(mode!=6)p.AcknowledgeFinalImage({seed,mode==7?99u:11u,p._presentPrepared},mode==8?-1:0,mode!=10);
  if(mode==9)p._finalImageContinuity.ForgetResetSeed();
  // A duplicate receipt cannot restore a seed invalidated by a generation toggle.
  if(mode==9)p.AcknowledgeFinalImage({seed,11,true},0,true);
  p.serial=2;seq=p.BeginFinalImageSource({11,7},{22,33});
  const xefg::FrameKey recovery{7,2,2,2};
  const bool reset=p.PrepareFinalImageReset(recovery,{11,{22,33},44,seq,102,0,xefg::GuideQuality::CleanRecovery},{});
  assert(reset==(mode!=0) && "a DXGI success without SDK acceptance cannot seed clean recovery");
  assert(p.PrepareFinalImageReset({8,2,2,2},{11,{22,33},44,seq,102,0,xefg::GuideQuality::CleanRecovery},{}));
  assert(p.PrepareFinalImageReset(recovery,{11,{22,33},44,seq+1,102,0,xefg::GuideQuality::CleanRecovery},{}));
 }
}
''')
 print('PASS actual Begin/Prepare/SDK commit/Acknowledge: seeded recovery, each rejected tag, override, Off, missing/foreign/failed receipt, duplicate after toggle, no SDK acceptance')
 f5=(ROOT/'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp').read_text()
 body=function(f5,'bool F5LegacyFlow::CurrentSceneCut(')+ '\n'+function(f5,'bool F5LegacyFlow::ReadSceneCut(')
 run(r'''#include "OptiScaler/dlssnr/amd/LegacyGuideSafety.h"
#include <cassert>
using namespace AmdPresentExperimental;
struct F5LegacyFlow{
 std::uintptr_t completedCutFence_=0;bool publishedCut_=true,cutUnread_=true;LegacyGuideSafety::FrameStamp completedCutFrame_{{22,33},44,5,1920,1080};
 void PollSafety(const LegacyGuideSafety::Completion* =nullptr){} // no new completion; production PollSafety owns fence/map proof
 bool CurrentSceneCut(const LegacyGuideSafety::FrameStamp&,const LegacyGuideSafety::Completion* =nullptr);bool ReadSceneCut(bool=true);
};
'''+body+r'''int main(){F5LegacyFlow f;auto frame=f.completedCutFrame_;assert(f.CurrentSceneCut(frame));assert(f.ReadSceneCut(false));assert(f.ReadSceneCut());assert(!f.ReadSceneCut());assert(f.CurrentSceneCut(frame));++frame.serial;assert(!f.CurrentSceneCut(frame));frame=f.completedCutFrame_;++frame.epoch;assert(!f.CurrentSceneCut(frame));frame=f.completedCutFrame_;++frame.source.identity;assert(!f.CurrentSceneCut(frame));}''')
 print('PASS actual F5 current exact stamp and unchanged NR peek/consume')
 header=(ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
 body=function(header,'bool ReadSceneCut(bool consume')
 run(r'''#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include <cassert>
#include <cstring>
#include <initializer_list>
using UINT=unsigned;struct D3D12_RANGE{unsigned a,b;};void Check(int r){assert(r==0);}
struct Readback{UINT values[2]{};int Map(unsigned,const D3D12_RANGE*,void** p){*p=values;return 0;}void Unmap(unsigned,const D3D12_RANGE*){}};
struct Context{bool sceneReadbackPending=true;Readback readback;Readback* flowScdReadback=&readback;
'''+body+r'''};
int main(){Context c;for(unsigned bits:{1u,2u,4u,8u,3u,0u}){c.readback.values[1]=bits;assert(c.ReadSceneCut(false)==((bits&1)!=0));assert(c.sceneReadbackPending);assert(c.ReadSceneCut()==((bits&1)!=0));assert(!c.sceneReadbackPending);c.sceneReadbackPending=true;}c.sceneReadbackPending=false;assert(!c.ReadSceneCut(false));}''')
 print('PASS actual FFX reader consumes current bit only; previous bits and stale readback are ignored')
if '--baseline' not in sys.argv:
 f5=(ROOT/'OptiScaler/dlssnr/amd/F5LegacyFlow.cpp').read_text()
 bodies='\n'.join(function(f5,n) for n in ['bool F5LegacyFlow::Submitted(', 'bool F5LegacyFlow::PollSafety(', 'bool F5LegacyFlow::CurrentSceneCut(', 'bool F5LegacyFlow::ReadSceneCut('])
 run(r'''#include "OptiScaler/dlssnr/amd/F5GuideCapture.h"
#include <chrono>
#include <cassert>
#include <cstring>
#include <cmath>
using namespace AmdPresentExperimental;
using UINT=unsigned;struct D3D12_RANGE{size_t a,b;};
#define FAILED(x) ((x)<0)
struct ID3D12CommandQueue{};struct ID3D12GraphicsCommandList{};
struct ID3D12Fence{uint64_t value=0;uint64_t GetCompletedValue(){return value;}};
struct ID3D12Resource{UINT data[6]{1};unsigned maps=0;long result=0;long Map(unsigned,const D3D12_RANGE*,void**p){++maps;*p=data;return result;}void Unmap(unsigned,const D3D12_RANGE*){}};
template<class T>struct Ptr{T* p=nullptr;T* Get(){return p;}T* operator->(){return p;}operator bool()const{return p;}void Reset(){p=nullptr;}Ptr&operator=(T* v){p=v;return *this;}};
struct F5LegacyFlow {
 LegacyGuideSafety::FirstInvalidCapture recordedCapture_{};
 LegacyGuideSafety::Gate safety_;LegacyGuideSafety::Sample recordedSample_{};
 LegacyGuideSafety::FrameStamp currentFrame_{},completedCutFrame_{};
 bool pending_=true,submitted_=false,cutUnread_=false,publishedCut_=false,cutRecorded_=true,statisticsRecorded_=false;
 std::uintptr_t completedCutFence_=0;uint64_t submittedValue_=0,transientSuppressed_=0;Ptr<ID3D12Fence> submittedFence_;
 Ptr<ID3D12Resource> cutReadback_,statisticsReadback_;
 bool failed_=false,valid_=true;std::string error_;ID3D12CommandQueue queue;
 ID3D12GraphicsCommandList list;Ptr<ID3D12CommandQueue> submittedQueue_;Ptr<ID3D12GraphicsCommandList> recordedList_{&list};
 struct{struct TuningType{float sceneCutThreshold=.5f;}tuning;TuningType& Tuning(){return tuning;}}flow_;
 bool TransientGuardAvailable(){return false;}
 bool Submitted(ID3D12CommandQueue*,ID3D12GraphicsCommandList*,ID3D12Fence*,uint64_t);bool PollSafety(const LegacyGuideSafety::Completion* =nullptr);bool CurrentSceneCut(const LegacyGuideSafety::FrameStamp&,const LegacyGuideSafety::Completion* =nullptr);bool ReadSceneCut(bool=true);
};
'''+bodies+r'''
int main(){F5LegacyFlow f;ID3D12Fence fence;ID3D12Resource cut;
 f.currentFrame_={{22,33},44,5,1920,1080};f.recordedSample_.frame=f.currentFrame_;f.cutReadback_=&cut;
 assert(!f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==0);
 assert(!f.Submitted(&f.queue,&f.list,&fence,4));assert(!f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==0);
 assert(f.Submitted(&f.queue,&f.list,&fence,5));fence.value=4;assert(!f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==0);
 fence.value=5;assert(f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==1);
 assert(f.ReadSceneCut(false));assert(f.ReadSceneCut());assert(!f.ReadSceneCut());assert(f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==1);
 auto old=f.currentFrame_;++f.currentFrame_.serial;f.recordedSample_.frame=f.currentFrame_;f.pending_=true;f.recordedList_=&f.list;
 assert(!f.CurrentSceneCut(f.currentFrame_));assert(f.Submitted(&f.queue,&f.list,&fence,6));assert(!f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==1);
 fence.value=6;cut.result=-1;assert(!f.CurrentSceneCut(f.currentFrame_));assert(!f.CurrentSceneCut(old));
 f.pending_=true;f.recordedList_=&f.list;f.currentFrame_.serial=7;f.recordedSample_.frame=f.currentFrame_;assert(f.Submitted(&f.queue,&f.list,&fence,7));
 fence.value=UINT64_MAX;cut.result=0;assert(!f.CurrentSceneCut(f.currentFrame_));assert(cut.maps==2);
}
''')
 print('PASS actual F5 Submitted/PollSafety: incomplete/unsubmitted/old serial/Map failure/device removal never current cut')
 src=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text();a=src.index('    if (!Config::Instance()->FGSkipReset.value_or_default())');b=src.index('    // xefg_swapchain.h',a)
 run(r'''#include <cassert>
struct Option{bool v=false;bool value_or_default(){return v;}};
struct Config{Option FGSkipReset;static Config* Instance(){static Config c;return &c;}};
int main(){bool _reset[]={true};unsigned fIndex=0;struct{bool resetHistory=false;}constData;
for(bool skip:{false,true}){Config::Instance()->FGSkipReset.v=skip;
'''.replace('#include <cassert>','#include <cassert>\n#include <initializer_list>')+src[a:b]+'''assert(constData.resetHistory==!skip);}}''')
 print('PASS actual Dispatch FGSkipReset override')
if '--baseline' not in sys.argv:
 menu=(ROOT/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
 guard=function(menu,'struct FinalImageAdmissionGuard')+';'
 start=menu.index('    std::optional<xefg::FrameKey> cutKey;');end=menu.index('    fg->SetInterpolationRect',start)
 reset=menu[start:end]
 run(r'''#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include "OptiScaler/dlssnr/amd/LegacyGuideSafety.h"
#include <optional>
#include <cassert>
struct XeFG_Dx12{
 xefg::CutContinuity continuity;unsigned skipped=0,frame=1,resetCount=0;bool reset=false;
 void SkipPresentAdmission(){++skipped;}
 unsigned FrameCount(){return frame;}unsigned LatencyFrameId(unsigned n){return n;}
 struct History{bool Prepare(unsigned,int){return false;}} history;auto& FinalImageHistory(){return history;}int GetIndex(){return frame%4;}
 std::optional<xefg::FrameKey> BindSourceFrame(uint64_t n,unsigned id){return xefg::FrameKey{7,n,unsigned(n%4),id};}
 bool PrepareFinalImageReset(const xefg::FrameKey& key,xefg::SourceFrame src,const xefg::SceneCutEvidence& cut){return continuity.Prepare(key,src,cut);}
 void SetReset(bool v,int=-1){reset=v;resetCount+=v;}
};
struct Guides{AmdPresentExperimental::LegacyGuideSafety::FrameStamp submittedFrame{};xefg::SceneCutEvidence cut{};bool reset=true,lowConfidence=false,bridgeReset=true,f5QualityResume=false,f5CleanRecovery=false,f5LocalConfidence=false;FrameLifecycle::ResetReason resetReason=FrameLifecycle::ResetReason::None;
'''+function((ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text(),'    bool ResetForNativeFg() const')+r'''
};
void Source(XeFG_Dx12& provider,bool usable,bool failed=false,bool cut=false,bool leased=true,
            bool lowConfidence=false,bool recovering=false,bool skipReset=false,long result=0){
 auto* cutOwner=&provider;auto* fg=&provider;
 const DlssNr::LegacyFrame::SourceStamp cutSource{22,33};
 struct{uintptr_t owner=11;uint64_t epoch=7;}cutWitness;
 auto sourceAttempt=provider.continuity.Begin(11,7,cutSource);
'''+guard+r'''
 FinalImageAdmissionGuard admissionGuard{cutOwner};
 auto* sourceLease=leased?fg:nullptr;
'''+next(l for l in menu.splitlines() if 'if(cutOwner && sourceLease!=fg)' in l)+r'''
 if(!usable)return;
 Guides guides{{cutSource,44,provider.frame,1920,1080},{},true};
 if(cut)guides.cut={cutSource,44,provider.frame};
 guides.lowConfidence=lowConfidence;
 guides.f5CleanRecovery=recovering;

'''+reset+r'''
 admissionGuard.handed=!failed;
 if(!failed){
     if(provider.reset && !skipReset)provider.continuity.RecordSdkReset(*cutKey);
     assert(provider.continuity.Acknowledge(*cutKey,11,7,true,result,provider.reset && !skipReset)==(result==0));
 }
 ++provider.frame;
}
int main(){XeFG_Dx12 f;Source(f,true);assert(!f.reset);Source(f,true,false,true);assert(f.reset);
 Source(f,true);assert(!f.reset);Source(f,false);Source(f,false);assert(f.skipped==2);
 Source(f,true);assert(f.reset);Source(f,true);assert(!f.reset);
 Source(f,true,true,true);assert(f.reset && f.skipped==3);Source(f,true);assert(f.reset);
 Source(f,true);assert(!f.reset);
 const auto resets=f.resetCount;Source(f,true,false,true,false);assert(f.resetCount==resets && f.skipped==4);
 Source(f,true);assert(f.reset);Source(f,true);assert(!f.reset);
 // The SDK kept the prior reset-bearing real input. This exact, clean
 // recovery frame must be able to interpolate from that seeded input.
 Source(f,true,false,false,true,true);assert(f.reset);
 Source(f,true,false,false,true,true,true);
 assert(!f.reset && "clean F5 recovery redundantly reset an acknowledged XeFG seed");
 Source(f,true,false,false,true,true);assert(f.reset);
 Source(f,true,false,false,true,true);assert(f.reset); // actual low confidence never bypasses
 Source(f,true,false,true,true,true,true);assert(f.reset); // current cut wins
 Source(f,true,true,false,true,true); // rejected tags never seed
 Source(f,true,false,false,true,true,true);assert(f.reset);
 Source(f,true,false,false,true,true,false,true); // overridden SDK reset never seeds
 Source(f,true,false,false,true,true,true);assert(f.reset);
 Source(f,true,false,false,true,true,false,false,0x087a0001); // not S_OK
 Source(f,true,false,false,true,true,true);assert(f.reset);
 Source(f,true,false,false,true,true);f.continuity.ForgetResetSeed(); // SDK toggle
 Source(f,true,false,false,true,true,true);assert(f.reset);
 Source(f,true,false,false,true,true);Source(f,false); // source gap invalidates the seed
 Source(f,true,false,false,true,true,true);assert(f.reset);
}
''')
 print('PASS actual final-image reset branch / early-return guard: exact seeded F5 recovery, unsafe guides, cuts, gaps, rejected tags, override, occlusion and SDK toggle')
if '--baseline' not in sys.argv:
 hook=(ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text();a=hook.index('    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;');b=hook.index('    // Final-image NR on the game',a)
 lease=hook[a:hook.index('    // Admit nonblocking DLSSG',a)]+function(hook, '    const auto needsNativeGuideLease =')+';\n'+function(hook,'    if (auto* native=state.currentFG;');release=hook[hook.index('    frameLock.Release();'):hook.index('    // End/Sleep')]
 run(r'''#include <cassert>
#include <initializer_list>
#define LOG_TRACE(...)
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=-14;
struct IFGFeature{struct{unsigned owner=2,locks=0,unlocks=0;void lock(unsigned n){++locks;owner=n;}void unlockThis(unsigned n){assert(n==owner);++unlocks;}bool isOwnedByCurrentThread(){return false;}unsigned getOwner(){return owner;}}Mutex;};
enum class FGOutput{XeFG,DLSSG,Other};enum class FGInput{Upscaler,Other};enum class SwapchainInteropApi{None,Other};
namespace DlssNr::Backend{bool PresentWorkRequested(){return false;}}
struct Option{bool v=true;bool value_or_default(){return v;}};
struct Config{Option DlssNrPresent,FGUseMutexForSwapchain;};
int main(){for(bool enabled:{false,true})for(bool target:{false,true}){
 IFGFeature first,replacement;struct{IFGFeature* currentFG;void* currentFeature=nullptr;FGOutput activeFgOutput=FGOutput::XeFG;FGInput activeFgInput=FGInput::Upscaler;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;}state{&first};
 Config settings;settings.FGUseMutexForSwapchain.v=enabled;settings.DlssNrPresent.v=target;auto* config=&settings;bool willPresent=true;
'''+lease+r'''
 assert(first.Mutex.locks==unsigned(enabled && target));
 assert((nativeSourceLease==&first)==(enabled && target)); // owner code 2 did not substitute for acquisition
 state.currentFG=&replacement;
'''+release+r'''
 assert(first.Mutex.unlocks==first.Mutex.locks);assert(replacement.Mutex.unlocks==0);
}}
''')
 print('PASS actual scoped outer lease: explicit off, actual acquisition despite owner code2, exact-provider release')
if '--baseline' not in sys.argv:
 header=(ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text();a=header.index('        bool currentSceneCut=false;');b=header.index('        // An older completed sample',a)
 completion=header[a:b]
 run(r'''#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include "OptiScaler/dlssnr/amd/LegacyGuideSafety.h"
#include "OptiScaler/dlssnr/amd/MotionEvidence.h"
#include <cassert>
using namespace AmdPresentExperimental;
namespace NC{inline uint64_t CpuNowNs(){return 0;}inline uint64_t ElapsedUs(uint64_t){return 0;}}
struct Context{
 struct {uint64_t completionWaitUs=0;bool completionWaited=false;}observation;
 bool snapshotRecorded=false;MotionEvidence::Completion guideCompletion{};struct{void* Get(){return this;}}queue,snapshotDepth,depth;
 bool guides=false,usingNative=false;unsigned frameGrant(){return 0;}bool WaitForFrame(unsigned){return true;}struct{void Reset(){}}heldBack;
 bool orderedFg=false,pipelined=false,guideSubmissionProven=true,stopped=false,useF5=false,lastReset=false;
 uint64_t serial=5;unsigned reads=0,existingWaits=0;
 struct Fence{uint64_t value=5;uint64_t GetCompletedValue(){return value;}} fenceObject;Fence* fence=&fenceObject;
 LegacyGuideSafety::FrameStamp lastGuideFrame{{22,33},44,5,1920,1080},submittedGuideFrame=lastGuideFrame;
 xefg::SceneCutEvidence currentCut{};
 struct F5{bool ReadSceneCut(bool){return true;}bool CurrentSceneCut(const LegacyGuideSafety::FrameStamp&,const LegacyGuideSafety::Completion* =nullptr){return true;}}f5Object;F5* f5Flow=&f5Object;
 uint64_t ObserveSnapshotCompletion(uint64_t,bool&){throw "unexpected snapshot wait on no-snapshot route";}
 void ReleaseBackBuffer(){++existingWaits;}bool ReadSceneCut(bool,bool=false){++reads;return true;}
 bool dx12OrderedFrame=false;template<class... A> bool PreviewDx12OrderedFrame(A&&...){throw "1.1.7.3 DX12 preview must not run when the option is off";}
 void Run(){const bool dx12OrderedGuides=false,submitCut=false;auto* guideFence=fence;auto* guideList=this;const auto guideEpoch=lastGuideFrame.epoch;const bool motionSubmissionProven=guideSubmissionProven;
'''+completion+r'''lastReset=currentSceneCut;} };
int main(){for(unsigned mode=0;mode<7;++mode){Context c;
 if(mode==1)c.pipelined=true;if(mode==2)c.guideSubmissionProven=false;if(mode==3)c.stopped=true;
 if(mode==4)c.fence->value=4;if(mode==5)c.fence->value=UINT64_MAX;if(mode==6)c.submittedGuideFrame.serial=4;
 c.Run();assert(bool(c.currentCut.submitSerial)==(mode==0));
 if(mode==0){assert(c.currentCut.submitSerial==5 && c.currentCut.guideEpoch==44 && c.currentCut.source==c.lastGuideFrame.source);}
 if(mode>=1 && mode<=5)assert(c.reads==0);
 assert(c.existingWaits==(mode==1?0u:1u));
}}'''.replace('if(mode==1)c.pipelined=true;if(mode==2)', 'if(mode==1)c.pipelined=true;\n if(mode==2)').replace('false;if(mode==3)','false;\n if(mode==3)').replace('value=4;if(mode==5)','value=4;\n if(mode==5)').replace('UINT64_MAX;if(mode==6)','UINT64_MAX;\n if(mode==6)'))
 print('PASS actual Context completed-readback branch: current submitted stamp only; pipelined/unsubmitted/stopped/incomplete/removed excluded')
