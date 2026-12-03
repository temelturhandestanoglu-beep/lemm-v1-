"""Compose the actual native lease, final-image selection, evaluation and original Present seams."""
from pathlib import Path
import argparse,subprocess,tempfile
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--mutation",choices=["recursive-evaluate","wrong-owner-release"])
args=parser.parse_args()
ROOT=Path(__file__).resolve().parents[1]
def function(src,signature):
 a=src.index(signature);b=src.index('{',a);depth=1;e=b+1
 while depth:
  depth+=(src[e]=='{')-(src[e]=='}');e+=1
 return src[a:e]
provider=(ROOT/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
menu=(ROOT/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
hook=(ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
owned=(ROOT/'OptiScaler/OwnedMutex.h').read_text()
a=menu.index('    if (usable || fg->FrameGenerationContext() == nullptr || !fgEnabled)')
b=menu.index('    // Frame generation on and its guides made',a)
evaluation=menu[a:b]
lease=hook[hook.index('    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;'):hook.index('    // Admit nonblocking DLSSG')] + function(hook, '    const auto needsNativeGuideLease =')+';\n'+function(hook,'    if (auto* native=state.currentFG;')
release=hook[hook.index('    frameLock.Release();'):hook.index('    // End/Sleep')]
a=hook.index('    const auto* hostGuideOwner = ')
b=hook.index('    if (finalImage)',a)
original=hook[a:b]
off=next(line for line in menu.splitlines() if 'if(cutOwner && sourceLease!=fg)return;' in line)
if args.mutation=='recursive-evaluate':
 before='cutOwner->EvaluateStateUnderLock(device.Get(), constants);'
 assert evaluation.count(before)==1,'missing production evaluation mutation anchor'
 evaluation=evaluation.replace(before,'cutOwner->EvaluateState(device.Get(), constants);')
elif args.mutation=='wrong-owner-release':
 before='guideLock.Release();'
 assert release.count(before)==1,'missing production release mutation anchor'
 release=release.replace(before,'State::Instance().currentFG->Mutex.unlockThis(2);')
code=r'''
#include <cassert>
#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include <memory>
#include <shared_mutex>
#include <iostream>
#include <format>
#include <string_view>
#include "tests/fg_lifecycle_boundary103.h"
#define LOG_FUNC(...)
#define LOG_DEBUG(...)
#define LOG_TRACE(...)
#define LOG_INFO(...) ((void)0)
// Diagnostic-only collaborators: lock/state transition bodies below remain production source.
namespace magic_enum {template<class T>std::string_view enum_name(T){return "fixture";}}
namespace LegacyLatency {bool CheckTimelineOwner(){return true;}}
namespace xefg_diag {
 inline std::string lastState;inline double lastStateMs=0;inline unsigned stateLines=0;
 bool Due(std::string&,const std::string&,double&,unsigned&){return false;}
}
struct OwnedMutex {
 std::shared_mutex native;unsigned owner=0,locks=0,unlocks=0,lastAcquired=0;bool held=false;
 void lock(unsigned id){assert(!held && "recursive acquisition inside actually leased FinalImageFrameGen");native.lock();held=true;lastAcquired=owner=id;++locks;}
 void unlockThis(unsigned id){assert(held && owner==id);held=false;owner=0;++unlocks;native.unlock();}
 bool try_lock(unsigned id){if(held)return false;lock(id);return true;}
 bool isOwnedByCurrentThread()const{return held;}
 unsigned getOwner(){return owner;}
};
'''+function(owned,'class OwnedLockGuard')+';\n'+function(owned,'class OwnedTryLockGuard')+r''';
struct ID3D12Device{};struct FG_Constants{unsigned flags=0;};
namespace FG_Flags{constexpr unsigned InfiniteDepth=1;}
enum class FGInput{Upscaler,Other};enum class FGOutput{XeFG,DLSSG,Other};enum class SwapchainInteropApi{None,Dx11wDx12,Other};
namespace Util{bool IsDx9BridgeHost(){return false;}}
class XeFG_Dx12;
using IFGFeature=XeFG_Dx12;
struct Option{bool value=true;bool value_or_default(){return value;}};
struct Config{Option DlssNrPresent,FGUseMutexForSwapchain;bool enabled=true;bool IsFGEnabled(){return enabled;}static Config* Instance(){static Config c;return &c;}};
// Live NR owners are absent in this XeFG lease fixture; the configured Present
// path remains the original trigger under test.
namespace DlssNr::Backend {bool PresentWorkRequested(){return false;}}
struct State{
 // Streamline publication/debug drawing are external sinks in this native
 // provider mutex fixture, covered by separate actual modern-owner tests.
 struct SL {
  template<class T>void modernSkipPresent(T*){}
  template<class T,class U>void modernDebugPresent(T*,U*,bool){}
  template<class T>void modernEndPresent(T*,bool){}
 } slFGInputs;
 IFGFeature* currentFG=nullptr;void* currentFeature=nullptr;void* currentFGSwapchain=this;
 bool isShuttingDown=false,fgChanged=false,scChanged=false,clearCapturedHudlesses=false;
 FGInput activeFgInput=FGInput::Upscaler;FGOutput activeFgOutput=FGOutput::XeFG;SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
 static State& Instance(){static State s;return s;}
};
namespace XeFGProxy{bool InitXeFG(){return true;}}
namespace Hudfix_Dx12{void ResetCounters(){}}
namespace Hudfix_Dx11{void ResetCounters(){}}
struct XeFG_Dx12 {
 enum class SdkGeneration{Off,On,Uncertain};SdkGeneration _sdkGeneration=SdkGeneration::Off;xefg::GenerationAccess access;auto GenerationAccess(){return &access;}xefg::NativePresentKey NativeKey(int)const{return {this,1,1,1};}bool PresentSafe(bool)const{return true;}
 virtual ~XeFG_Dx12()=default;
 OwnedMutex Mutex;bool _infiniteDepth=false,active=true,paused=false;void* _fgContext=this;
 unsigned evaluations=0,creates=0,destroys=0,deactivations=0,tags=0;
 bool _interpolationFailed=false,_admissionFailed=false,_isActive=true;
 struct{void reset(){}}_depthInvert;
 void CreateContext(ID3D12Device*,FG_Constants&){assert(Mutex.held);++creates;_fgContext=this;}
 void DestroyFGContext(){assert(Mutex.held);++destroys;_fgContext=nullptr;}
 void UpdateTarget(){assert(Mutex.held);}
 void Activate(){assert(Mutex.held);active=true;}
 void Deactivate(){assert(Mutex.held);active=false;++deactivations;}
 bool IsActive(){return active;}bool IsPaused(){return paused;}
 void ReleaseResourceCopies(){assert(Mutex.held);}
 void* FrameGenerationContext(){return _fgContext;}
 void EvaluateState(ID3D12Device*,FG_Constants&);
 // Adapter querying is exercised independently by the XeFG memory fixture.
 void ObserveMemoryBudget(ID3D12Device*){}
 // Admission retries are covered with the real provider bodies in test_xefg_admission_recovery1172.py.
 bool TryRecoverAdmission(){return false;}
 void EvaluateStateUnderLock(ID3D12Device*,FG_Constants&);
};
'''+function(provider,'void XeFG_Dx12::EvaluateState(')+'\n'+function(provider,'void XeFG_Dx12::EvaluateStateUnderLock(')+r'''
// These native XeFG ownership cases must not enter the host-only ANR guard.
struct DLSSG_Dx12:XeFG_Dx12{bool HostGuidePresentSafe()const{assert(false && "unexpected ANR host admission");return false;}
 bool DanielPresentSafe()const{assert(false && "unexpected Daniel admission in XeFG-only fixture");return false;}};
void FinalImage(IFGFeature* fg,IFGFeature* sourceLease,bool scoped,bool usable=true){
 auto* cutOwner=scoped?fg:nullptr;
 // Production explicit-off gate is before state evaluation and FG tags.
'''+off+r'''
 const bool fgEnabled=Config::Instance()->enabled;
 struct{ID3D12Device device;ID3D12Device* Get(){return &device;}}device;
 FG_Constants constants{};++fg->evaluations;
'''+evaluation+r'''
 if(scoped){assert(fg->Mutex.held && fg->Mutex.owner==2 && "fgChanged released the caller's outer ownership");++fg->tags;}
 else assert(!fg->Mutex.held && "standalone wrapper must release only its own lease");
}
using HRESULT=long;using UINT=unsigned;constexpr HRESULT S_OK=0,DXGI_ERROR_WAS_STILL_DRAWING=-14;struct IDXGISwapChain{};using IDXGISwapChain1=IDXGISwapChain;struct DXGI_PRESENT_PARAMETERS{};
IFGFeature* originalOwner=nullptr;bool expectOuter=false;unsigned originals=0;HRESULT expectedResult=0;
HRESULT o_FGSCPresent(IDXGISwapChain*,UINT sync,UINT flags){
 assert(sync==3 && flags==17);assert(originalOwner->Mutex.held==expectOuter);++originals;return expectedResult;
}
HRESULT o_FGSCPresent1(IDXGISwapChain1* sc,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p){assert(p);return o_FGSCPresent(sc,sync,flags);}
// Production's shared forwarding entry passes XeFG through unchanged. Keep its
// native continuation real; reject accidental selection of the DLSSG-only path.
template<class Forward> HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward forward,std::nullptr_t,bool){
 assert(State::Instance().activeFgOutput==FGOutput::XeFG);return forward();
}
HRESULT Outer(XeFG_Dx12& object,bool present1=false){
 auto& state=State::Instance();state.currentFG=&object;auto* config=Config::Instance();bool willPresent=true;
 bool nativeForwarded=false;const bool fgFeatureActive=object.IsActive();
'''+lease+r'''
 auto* fg=state.currentFG;auto* xefgOwner=fg;int xefgSource=1;const bool finalImageOwned=true,finalImagePrepared=true;
 // Lifecycle admission is outside this cut-history boundary composition.
 const auto lifecycleRole=FrameLifecycle::PresentRole::Physical;
 FinalImage(&object,nativeSourceLease,true);
 originalOwner=&object;expectOuter=guideLock.Owner()!=nullptr;
 IDXGISwapChain chain;auto* This=&chain;DXGI_PRESENT_PARAMETERS parameters;
 const auto* pPresentParameters=present1?&parameters:nullptr;UINT SyncInterval=3,Flags=17;HRESULT result;
'''+original+r'''
 // Changing the latest global pointer cannot choose the provider to unlock.
 static XeFG_Dx12 foreign;state.currentFG=&foreign;
'''+release+r'''
 assert(!object.Mutex.held && foreign.Mutex.unlocks==0);
 return result;
}
int main(){
 auto& state=State::Instance();auto* config=Config::Instance();
 XeFG_Dx12 normal;assert(Outer(normal)==0);assert(normal.Mutex.locks==1 && normal.Mutex.unlocks==1 && normal.tags==1);
 XeFG_Dx12 changed;state.fgChanged=state.scChanged=true;expectedResult=-1;
 assert(Outer(changed,true)==-1);assert(changed.destroys==1 && changed.tags==1 && !state.fgChanged && !state.scChanged);
 assert(changed.Mutex.locks==1 && changed.Mutex.unlocks==1);
 expectedResult=0;assert(Outer(changed)==0);assert(changed.creates==1 && changed.Mutex.locks==2 && changed.Mutex.unlocks==2);
 XeFG_Dx12 disabled;config->enabled=false;state.fgChanged=true;assert(Outer(disabled)==0);
 assert(disabled.deactivations==1 && disabled.Mutex.locks==1 && disabled.Mutex.unlocks==1);config->enabled=true;
 XeFG_Dx12 off;config->FGUseMutexForSwapchain.value=false;assert(Outer(off)==0);
 assert(off.evaluations==0 && off.tags==0 && off.Mutex.locks==0 && off.Mutex.unlocks==0);config->FGUseMutexForSwapchain.value=true;
 XeFG_Dx12 standalone;state.fgChanged=true;FinalImage(&standalone,nullptr,false);
 assert(standalone.Mutex.locks==1 && standalone.Mutex.unlocks==1 && standalone.Mutex.lastAcquired==555 && !standalone.Mutex.held);
 // Existing TaskB successful lease remains owned until its caller releases it.
 XeFG_Dx12 modern;
 {OwnedTryLockGuard lease(modern.Mutex,556);assert(lease);state.fgChanged=true;FG_Constants constants{};ID3D12Device device;
 modern.EvaluateStateUnderLock(&device,constants);assert(modern.Mutex.held && modern.Mutex.owner==556);}
 assert(modern.Mutex.locks==1 && modern.Mutex.unlocks==1);
 assert(originals==5);
 std::cout<<"PASS composed production lease -> final-image evaluation -> original Present/Present1 -> exact release: normal, fgChanged/recreate, disabled, explicit-off, standalone and TaskB owner556\n";
}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d);(p/'test.cpp').write_text(code)
 subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-pthread','-include',str(ROOT/'OptiScaler/diagnostics/HostProgress.h'),'-I',str(ROOT),str(p/'test.cpp'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True,timeout=20)
