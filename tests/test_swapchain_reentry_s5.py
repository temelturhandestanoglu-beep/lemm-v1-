#!/usr/bin/env python3
"""Run full production fullscreen/resize bodies against instrumented boundaries.

OwnedMutex/guards and five wrapper methods are compiled from current sources.
The underlying mutex spy throws instead of actually deadlocking. Native DXGI,
resource teardown, GPU idle and provider lifetime are stubs; no hardware claim.
"""
import argparse, hashlib, json, subprocess
from pathlib import Path
from swapchain_lifetime_140 import function

FIXTURE=r'''
#include <atomic>
#include <cstdint>
#include <thread>
#include <mutex>
#include <shared_mutex>
#include <memory>
#include <optional>
#include <vector>
#include <functional>
#include <stdexcept>
#include <string>
#include <iostream>
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
#define LOG_TRACE(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define USE_LOCAL_MUTEX
#define STDMETHODCALLTYPE
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(p) p
using UINT=unsigned;using UINT64=uint64_t;using BOOL=bool;using HWND=void*;using HRESULT=int32_t;
using DXGI_FORMAT=int;using DXGI_COLOR_SPACE_TYPE=int;
constexpr HRESULT S_OK=0,E_FAIL=-1,DXGI_ERROR_DEVICE_REMOVED=-2,DXGI_ERROR_WAS_STILL_DRAWING=-3;
constexpr UINT DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8,DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING=512;
constexpr int DXGI_FORMAT_R16G16B16A16_FLOAT=10,DXGI_FORMAT_R10G10B10A2_UNORM=24;
constexpr int DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709=1,DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020=2;
constexpr UINT DXGI_SWAP_CHAIN_COLOR_SPACE_SUPPORT_FLAG_PRESENT=1;
constexpr int IID_IUnwrappedDXGISwapChain=99;
void Check(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
struct MutexSpy {
 std::mutex gate;bool held=false;std::thread::id thread;
 void lock(){std::lock_guard lock(gate);if(held)throw std::runtime_error(thread==std::this_thread::get_id()?"recursive-lock":"foreign-lock-would-wait");held=true;thread=std::this_thread::get_id();}
 bool try_lock(){std::lock_guard lock(gate);if(held)return false;held=true;thread=std::this_thread::get_id();return true;}
 void unlock(){std::lock_guard lock(gate);Check(held && thread==std::this_thread::get_id(),"invalid-unlock");held=false;}
};
// @mutex@
struct IUnknown{int refs=1;void AddRef(){++refs;}void Release(){--refs;}};
struct IDXGIOutput{};struct DXGI_PRESENT_PARAMETERS{};
struct DXGI_SWAP_CHAIN_DESC{UINT BufferCount=2;};struct DXGI_SWAP_CHAIN_DESC1{UINT BufferCount=2;};
struct Native: IUnknown {
 unsigned calls=0;HRESULT result=S_OK;std::function<void()> callback;bool notifying=false;
 void Notify(){if(callback&&!notifying){notifying=true;callback();notifying=false;}}
 HRESULT SetFullscreenState(BOOL,IDXGIOutput*){++calls;Notify();return result;}
 HRESULT ResizeBuffers(UINT,UINT,UINT,DXGI_FORMAT,UINT){++calls;return result;}
 HRESULT ResizeBuffers1(UINT,UINT,UINT,DXGI_FORMAT,UINT,const UINT*,IUnknown* const*){++calls;return result;}
 HRESULT Present(UINT,UINT){++calls;Notify();return result;}HRESULT Present1(UINT,UINT,const DXGI_PRESENT_PARAMETERS*){++calls;Notify();return result;}
 HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC* p){*p={};return S_OK;}HRESULT GetDesc1(DXGI_SWAP_CHAIN_DESC1* p){*p={};return S_OK;}
 HRESULT GetBuffer(UINT,IUnknown**){return E_FAIL;}HRESULT QueryInterface(int,void** p){*p=nullptr;return E_FAIL;}
 HRESULT CheckColorSpaceSupport(int,UINT* p){*p=1;return S_OK;}HRESULT SetColorSpace1(int){return S_OK;}
};using IDXGISwapChain=Native;
namespace DanielSwapchainInterop{
 unsigned retries=0,cancellations=0;Native* endpoint=nullptr;
 void RetryPending(Native* native){++retries;endpoint=native;Check(native && native->calls==0,"binding retry must precede native Present");}
 void CancelPending(Native*){++cancellations;}
 struct ResizeReceipt{bool Current()const{return true;}IUnknown* TakeQueue(){return nullptr;}};
 HRESULT ForwardResizeBuffers1(Native* native,UINT count,UINT width,UINT height,DXGI_FORMAT format,
     UINT flags,const UINT* masks,IUnknown*const* queues,ResizeReceipt&){
     return native->ResizeBuffers1(count,width,height,format,flags,masks,queues);
 }
}
struct QueueIdleSet{HRESULT Capture(UINT,IUnknown* const*){return S_OK;}};
struct Flag {bool value=false;bool value_or_default(){return value;}};
struct Config{Flag FGUseMutexForSwapchain{true},OverrideVsync,FGDontUseSwapchainBuffers,ForceHDR,UseHDR10,SkipColorSpace;bool IsFGEnabled(){return false;}static Config* Instance(){static Config c;return &c;}};
enum class FGNvngxReplacement{None,Enabled};enum class FGOutput{NoFG,XeFG,FSRFG,DLSSG};
struct FG{OwnedMutex Mutex;bool active=true;bool IsActive(){return active;}};
struct State{FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::Enabled;FGOutput activeFgOutput=FGOutput::FSRFG;FG* currentFG=nullptr;
 bool realExclusiveFullscreen=false,fgResetCapturedResources=false,fgOnlyUseCapturedResources=false,fgChanged=false,scChanged=false,SCExclusiveFullscreen=false,SCAllowTearing=false,reflexLimitsFps=false;
 void* currentD3D12Device=nullptr;void* currentFeature=nullptr;float screenWidth=0,screenHeight=0,lastMipBias=0,lastMipBiasMax=0;std::vector<IUnknown*> scBuffers;DXGI_SWAP_CHAIN_DESC currentSwapchainDesc;
 static State& Instance(){static State s;return s;}};
namespace Util{void GetDeviceRemovedReason(void*){}};
struct ScopedSkipHeapCapture{};
namespace DlssNr::LegacyFrame{void ResizeColor(Native*){}void ChangedColor(Native*,int){}};
namespace MenuOverlayDx{HRESULT PrepareRenderTargetCleanup(bool){return S_OK;}HRESULT CleanupRenderTarget(bool,HWND){return S_OK;}void SpaceFrameGenerationPresent(UINT){}};
namespace IdentifyGpu{struct GPU{bool dxgiIsDxvk=false;};GPU& getPrimaryGpu(){static GPU g;return g;}};
namespace InputCommon{bool can_limit_fps(){return false;}}namespace FrameLimit{void sleep(bool){}}
bool IsCompositionWindow(HWND){return true;}HWND FindCompositionWindow(){return nullptr;}
HRESULT LocalPresent(Native* n,UINT s,UINT f,const DXGI_PRESENT_PARAMETERS* p,IUnknown*,HWND,bool,Native*){return p?n->Present1(s,f,p):n->Present(s,f);}
struct WrappedIDXGISwapChain4{
 OwnedMutex _localMutex;Native* _real;Native* _real1;Native* _real3;bool _composition=false,_uwp=false,_isD3D11=false;HWND _handle=nullptr;UINT _lastFlags=0;IUnknown* _device=nullptr;QueueIdleSet _idleQueues;
 std::uintptr_t _lifecycleOwner=1;bool _retired=false;
 HRESULT WaitForGPUIdle(){return S_OK;}void CheckForHdrOutput(){}
 HRESULT SetFullscreenState(BOOL,IDXGIOutput*);HRESULT ResizeBuffers(UINT,UINT,UINT,DXGI_FORMAT,UINT);HRESULT ResizeBuffers1(UINT,UINT,UINT,DXGI_FORMAT,UINT,const UINT*,IUnknown* const*);
 HRESULT PresentImpl(UINT,UINT);HRESULT Present1Impl(UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
};
// @methods@
int main(int argc,char** argv){try{
 Check(argc==3,"case and method required");std::string test=argv[1],entry=argv[2];Native n;WrappedIDXGISwapChain4 w{{},&n,&n,&n};FG fg,other;State::Instance().currentFG=&fg;
 bool local=test.find("local")!=std::string::npos;bool foreign=test.find("foreign")!=std::string::npos;
 uint32_t label=local?(test.ends_with("5")?5:4):3;
 if(test=="native-error")n.result=E_FAIL;
 if(test=="no-provider")State::Instance().currentFG=nullptr;
 if(test=="mutex-disabled")Config::Instance()->FGUseMutexForSwapchain.value=false;
 if(test=="replace-provider")n.callback=[&]{State::Instance().currentFG=&other;};
 if(test=="nested-resize")n.callback=[&]{Check(w.ResizeBuffers(0,1280,720,28,0)==S_OK,"nested resize failed");};
 if(test=="nested-resize1")n.callback=[&]{Check(w.ResizeBuffers1(0,1280,720,28,0,nullptr,nullptr)==S_OK,"nested resize1 failed");};
 bool held=local||test=="same-provider"||test=="foreign-provider";OwnedMutex* m=local?&w._localMutex:&fg.Mutex;
 std::atomic<bool> ready=false,finish=false;std::thread holder;
 if(held&&foreign){holder=std::thread([&]{m->lock(label);ready=true;while(!finish.load())std::this_thread::yield();m->unlockThis(label);});while(!ready.load())std::this_thread::yield();}
 else if(held)m->lock(label);
 HRESULT hr=E_FAIL;std::string error;
 auto operation=[&]{if(entry=="fullscreen")return w.SetFullscreenState(true,nullptr);if(entry=="resize")return w.ResizeBuffers(0,1280,720,28,0);return w.ResizeBuffers1(0,1280,720,28,0,nullptr,nullptr);};
 if(test=="via-present"||test=="via-present1")n.callback=[&]{Check(operation()==S_OK,"present callback failed");};
 try{if(test=="via-present")hr=w.PresentImpl(1,0);else if(test=="via-present1"){DXGI_PRESENT_PARAMETERS p;hr=w.Present1Impl(1,0,&p);}else hr=operation();}catch(const std::exception& e){error=e.what();}
 uint32_t remaining=m->getOwner(),fgRemaining=fg.Mutex.getOwner(),otherRemaining=other.Mutex.getOwner();
 if(held&&foreign){finish=true;holder.join();}else if(held)m->unlockThis(label);
 // Release any baseline leaked provider guard in the test, without hiding the observation.
 if(!held&&fg.Mutex.isOwnedByCurrentThread())fg.Mutex.unlockThis(fg.Mutex.getOwner());
 if(foreign){Check(error=="foreign-lock-would-wait","foreign owner was bypassed instead of synchronized");Check(n.calls==0,"foreign owner reached native operation");}
 else{Check(error.empty(),error.c_str());Check(hr==n.result,"native HRESULT altered");Check(n.calls==((test=="nested-resize"||test=="nested-resize1"||test=="via-present"||test=="via-present1")?2u:1u),"wrong native call count");}
 if(held)Check(remaining==label,"borrowed/foreign lock was released");
 if(!held || local)Check(fgRemaining==0,"provider acquired by operation leaked");
 Check(otherRemaining==0,"replacement provider lock changed");
 Check(DanielSwapchainInterop::retries==((test=="via-present"||test=="via-present1")?1u:0u),"unexpected binding retry outside real Present");
 if(DanielSwapchainInterop::retries)Check(DanielSwapchainInterop::endpoint==&n,"retry used a different native object");
 Check(DanielSwapchainInterop::cancellations==0,"implicit/failed resize cancelled creation binding");
 std::cout<<"PASS "<<test<<" "<<entry<<'\n';return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
'''

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--source-ref');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 root=Path(__file__).resolve().parents[1];raw=(root/'OptiScaler/OwnedMutex.h').read_text();mutex=raw[raw.index('class OwnedMutex'):].replace('std::shared_mutex mtx;','MutexSpy mtx;')
 sigs=['HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetFullscreenState(', 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers(', 'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(', 'HRESULT WrappedIDXGISwapChain4::PresentImpl(', 'HRESULT WrappedIDXGISwapChain4::Present1Impl(']
 if a.source_ref:
  text=subprocess.check_output(['git','show',a.source_ref+':OptiScaler/wrapped/wrapped_swapchain.cpp'],cwd=root,text=True)
  def extract(sig):
   start=text.index(sig);brace=text.index('{',start);depth=1;end=brace+1
   while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
   return text[start:end]
  methods='\n'.join(extract(sig) for sig in sigs)
 else:methods='\n'.join(function('OptiScaler/wrapped/wrapped_swapchain.cpp',s) for s in sigs)
 code=('#include '+repr(str(root/'tests/native_owner103_boundary_fake.h'))+'\n').replace("'",'"')+FIXTURE.replace('// @mutex@',mutex).replace('// @methods@',methods);src=a.out/'probe.cpp';src.write_text(code);exe=a.out/'probe'
 cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-pthread',str(src),'-o',str(exe)]
 b=subprocess.run(cmd,capture_output=True,text=True);result={'compile_exit_code':b.returncode,'command':cmd,'compile_output':b.stdout+b.stderr,'production_sha256':hashlib.sha256(methods.encode()).hexdigest(),'cases':[]}
 if b.returncode:print(b.stderr)
 else:
  for entry in ['fullscreen','resize','resize1']:
   cases=['free','native-error','no-provider','mutex-disabled','same-local4','same-local5','foreign-local4','foreign-local5','same-provider','foreign-provider','via-present','via-present1']
   if entry=='fullscreen':cases+=['replace-provider','nested-resize','nested-resize1']
   for c in cases:
    r=subprocess.run([str(exe),c,entry],capture_output=True,text=True,timeout=10);result['cases'].append({'case':c,'entry':entry,'exit_code':r.returncode,'output':r.stdout+r.stderr});print(entry,c,r.returncode,(r.stdout+r.stderr).strip())
 (a.out/'results.json').write_text(json.dumps(result,indent=2));return int(b.returncode!=0 or any(c['exit_code'] for c in result['cases']))
if __name__=='__main__':raise SystemExit(main())
