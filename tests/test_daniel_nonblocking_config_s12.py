"""Exercise real Daniel admission, menu routing and state evaluation with the optional swapchain mutex disabled. Native graphics/SDK are controlled boundaries."""
from pathlib import Path
import sys,re,subprocess,os,json,hashlib,argparse
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
repo=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(repo/'tests'))
from test_daniel_pending_retirement import compose,function
fixture,methods=compose(repo)
mutex=(repo/'OptiScaler/OwnedMutex.h').read_text();mutex=mutex[mutex.index('class OwnedMutex'):]
# The shared lifecycle fixture supplies a mock try guard; this replay uses the
# real OwnedMutex and both real RAII guards instead.
fixture=re.sub(r'struct OwnedTryLockGuard\{[^\n]+\n','',fixture)
fixture=re.sub(r'struct DummyMutex\{[^\n]+\n',mutex+'\nusing DummyMutex=OwnedMutex;\n',fixture)
fixture='#include "'+str(repo/'tests/fg_lifecycle_boundary103.h')+'"\n#include <diagnostics/HostProgress.h>\n#include <shared_mutex>\n#include <thread>\n#include <future>\n#include <iostream>\n'+fixture
assert 'DLSSG_Common* currentFG=nullptr;' in fixture
fixture=fixture.replace('struct State{','struct DLSSG_Dx12;struct State{').replace('DLSSG_Common* currentFG=nullptr;','DLSSG_Dx12* currentFG=nullptr;')
fixture=fixture.replace('void*currentFGSwapchain=this;','IUnknown* currentFGSwapchain=reinterpret_cast<IUnknown*>(this);')
fixture=fixture.replace('bool IsPaused(){','void* FrameGenerationContext(){return _device;}\nbool IsPaused(){')
hook=(repo/'OptiScaler/hooks/FG_Hooks.cpp').read_text();menu=(repo/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
early=function(hook,'    if ((Flags & DXGI_PRESENT_DO_NOT_WAIT) != 0 && state.activeFgOutput == FGOutput::DLSSG &&')
match=function(hook,'template<class Current>\nstatic DlssgSourceMatch MatchDlssgSource(')
route=function(menu,'    if (usable || fg->FrameGenerationContext() == nullptr || !fgEnabled)')
fixture+=r'''
using IFGFeature=DLSSG_Dx12;
constexpr unsigned DXGI_PRESENT_DO_NOT_WAIT=8;
constexpr int DXGI_ERROR_WAS_STILL_DRAWING=static_cast<int>(0x887a000au);
// The source is the currently published owner. COM identity and native graphics
// are boundaries; the production owner matcher and admission block are retained.
using IDXGISwapChain1=IUnknown;
enum class DlssgSourceMatch {Owner,Foreign,Unknown};
static std::uintptr_t FGSwapchainIdentity(IUnknown* source){return reinterpret_cast<std::uintptr_t>(source);}
'''+match+r'''
int o_FGSCPresent(void*,unsigned,unsigned){std::abort();}
int o_FGSCPresent1(void*,unsigned,unsigned,const void*){std::abort();}
namespace MenuOverlayDx {
void FinalImageFrameGen(void*,IFGFeature* sourceLease){
 auto* fg=State::Instance().currentFG;DLSSG_Dx12* cutOwner=nullptr;
 bool fgEnabled=Config::Instance()->enabled,usable=fgEnabled;
 struct {ID3D12Device value;ID3D12Device* Get(){return &value;}}device;FG_Constants constants;
'''+route+r'''
}}
int Admission(){
 auto& state=State::Instance();auto* config=Config::Instance();
 auto* This=state.currentFGSwapchain;const unsigned SyncInterval=0;const void* pPresentParameters=nullptr;
 const unsigned Flags=DXGI_PRESENT_DO_NOT_WAIT;
 bool mutexUsed=false;IFGFeature* mutexOwner=nullptr;IFGFeature* nativeSourceLease=nullptr;
 // This composition selects only DLSSG; it has no SDK transaction entry.
 const auto lifecycleRole=FrameLifecycle::PresentRole::Physical;
'''+function(hook,'    const auto forwardOriginal =')+';\n'+early+r'''
 MenuOverlayDx::FinalImageFrameGen(nullptr,nativeSourceLease);
 if(mutexUsed && mutexOwner)mutexOwner->Mutex.unlockThis(2);
 return 0;
}
int main(int argc,char**argv){
 const bool setting=argc>1&&std::string(argv[1])=="true";
 State::Instance().activeFgNvngx=FGNvngxReplacement::Daniel;
 DLSSG_Dx12 presenter;State::Instance().currentFG=&presenter;
 Config::Instance()->FGUseMutexForSwapchain=setting;
 Config::Instance()->enabled=true;Config::Instance()->FGEnabled=true;
 std::promise<void> held,release;auto heldFuture=held.get_future();auto releaseFuture=release.get_future();
 std::thread holder([&]{presenter.Mutex.lock(555);held.set_value();releaseFuture.wait();presenter.Mutex.unlockThis(555);});heldFuture.wait();
 std::promise<void> started;auto startFuture=started.get_future();
 auto call=std::async(std::launch::async,[&]{started.set_value();return Admission();});startFuture.wait();
 const bool blocked=call.wait_for(std::chrono::milliseconds(150))!=std::future_status::ready;
 release.set_value();holder.join();const int result=call.get();
 std::cout<<"mutex_setting="<<setting<<" do_not_wait=1 blocked_until_foreign_release="<<blocked
 <<" result="<<std::hex<<static_cast<unsigned>(result)<<std::dec<<" final_owner="<<presenter.Mutex.getOwner()<<'\n';
 return (blocked || result!=DXGI_ERROR_WAS_STILL_DRAWING || presenter.Mutex.getOwner()!=0)?1:0;
}
'''
source=out/'daniel_mutex_off.cpp';source.write_text(fixture);binary=out/'daniel_mutex_off'
cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Wno-unused-parameter','-Wno-unused-variable','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread','-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/streamline'),'-I'+str(repo/'external/nvngx_dlss_sdk'),str(source),'-o',str(binary)]
build=subprocess.run(cmd,capture_output=True,text=True);(out/'daniel_mutex_off_compile.log').write_text(build.stdout+build.stderr);print('compile_exit',build.returncode)
rows=[]
if build.returncode:print(build.stderr)
else:
 for setting in ['true','false']:
  r=subprocess.run([str(binary),setting],capture_output=True,text=True,timeout=10,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
  row=dict(setting=setting,exit_code=r.returncode,output=r.stdout+r.stderr);rows.append(row);print(row)
(out/'daniel_mutex_off_results.json').write_text(json.dumps(dict(compile_exit=build.returncode,command=cmd,cases=rows,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),production_sha256={str(p.relative_to(repo)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [repo/'OptiScaler/OwnedMutex.h',repo/'OptiScaler/hooks/FG_Hooks.cpp',repo/'OptiScaler/menu/menu_overlay_dx.cpp',repo/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp',repo/'OptiScaler/framegen/dlssg/DLSSG_Common.cpp',repo/'OptiScaler/diagnostics/HostProgress.h',repo/'OptiScaler/diagnostics/HostProgressState.h']},production_functions=['FGHooks early DLSSG admission','MenuOverlayDx state-evaluation routing','DLSSG_Dx12 EvaluateState and EvaluateStateUnderLock','OwnedMutex'],boundaries='CPU composition only; full FGPresent/Menu and native graphics are not executed'),indent=2)+'\n')
raise SystemExit(int(bool(build.returncode) or any(x['exit_code'] for x in rows)))
