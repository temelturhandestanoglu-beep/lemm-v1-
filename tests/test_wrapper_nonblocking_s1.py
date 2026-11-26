#!/usr/bin/env python3
"""Execute actual PresentImpl/Present1Impl with observable lock/wait boundaries.

Unsafe blocking in the baseline throws from a boundary spy, rather than hanging
or invoking undefined recursive locking. Production method and guard bodies are
used. Native graphics, frame preparation, composition lookup and pacing are spies.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from swapchain_lifetime_140 import function

FIXTURE=r'''
#include <atomic>
#include <cstdint>
#include <thread>
#include <mutex>
#include <shared_mutex>
#include <optional>
#include <memory>
#include <stdexcept>
#include <string>
#include <iostream>
#define LOG_WARN(...) ((void)0)
#define USE_LOCAL_MUTEX
using UINT=unsigned;using HWND=void*;using HRESULT=std::int32_t;
constexpr HRESULT S_OK=0, DXGI_ERROR_WAS_STILL_DRAWING=static_cast<HRESULT>(0x887a000au), DXGI_ERROR_DEVICE_REMOVED=static_cast<HRESULT>(0x887a0005u);
constexpr UINT DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8,DXGI_PRESENT_ALLOW_TEARING=512;
void Check(bool ok,const char* what){if(!ok)throw std::runtime_error(what);}
struct MutexSpy{
    std::mutex gate;bool held=false;std::thread::id thread;
    static inline unsigned blocks=0,tries=0,unlocks=0;
    void lock(){std::lock_guard guard(gate);++blocks;Check(!held,"blocking acquisition on held mutex (would wait/reenter)");held=true;thread=std::this_thread::get_id();}
    bool try_lock(){std::lock_guard guard(gate);++tries;if(held)return false;held=true;thread=std::this_thread::get_id();return true;}
    void unlock(){std::lock_guard guard(gate);Check(held && thread==std::this_thread::get_id(),"invalid underlying unlock");++unlocks;held=false;}
};
// @mutex@
struct DXGI_PRESENT_PARAMETERS{int sentinel=91;};
struct Native{
 unsigned calls=0,lastSync=0,lastFlags=0;const DXGI_PRESENT_PARAMETERS* params=nullptr;
 HRESULT result=S_OK;
 HRESULT Present(UINT sync,UINT flags){++calls;lastSync=sync;lastFlags=flags;params=nullptr;return result;}
 HRESULT Present1(UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p){++calls;lastSync=sync;lastFlags=flags;params=p;return result;}
};
namespace DanielSwapchainInterop{
 static unsigned attempts=0;static Native* endpoint=nullptr;
 void RetryPending(Native* native){++attempts;endpoint=native;Check(native && native->calls==0,"retry must precede native Present");}
}
enum class FGOutput{NoFG,XeFG,DLSSG};
struct State{bool reflexLimitsFps=false;FGOutput activeFgOutput=FGOutput::NoFG;static State& Instance(){static State s;return s;}};
namespace IdentifyGpu{struct Gpu{bool dxgiIsDxvk=false;};Gpu& getPrimaryGpu(){static Gpu g;return g;}}
namespace InputCommon{bool can_limit_fps(){return false;}}
namespace FrameLimit{static unsigned sleeps=0;void sleep(bool){++sleeps;}}
namespace MenuOverlayDx{static unsigned waits=0;void SpaceFrameGenerationPresent(UINT flags){if(!(flags&(DXGI_PRESENT_TEST|DXGI_PRESENT_DO_NOT_WAIT)))++waits;}}
static bool compositionMissing=false;
bool IsCompositionWindow(HWND){return !compositionMissing;}
HWND FindCompositionWindow(){return nullptr;}
static unsigned localCalls=0;
HRESULT LocalPresent(Native* real,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p,void*,HWND,bool,Native*){
 ++localCalls;return p?real->Present1(sync,flags,p):real->Present(sync,flags);
}
struct WrappedIDXGISwapChain4{
 Native* _real;Native* _real1;OwnedMutex _localMutex;bool _composition=false,_uwp=false;HWND _handle=reinterpret_cast<HWND>(1);void* _device=nullptr;
 std::uintptr_t _lifecycleOwner=1;bool _retired=false;
 HRESULT PresentImpl(UINT,UINT);HRESULT Present1Impl(UINT,UINT,const DXGI_PRESENT_PARAMETERS*);
};
// @present@
// @present1@
int main(int argc,char** argv){try{
 Check(argc==3,"case and entrypoint required");std::string test=argv[1];bool p1=std::string(argv[2])=="1";
 Native native;WrappedIDXGISwapChain4 w{&native,&native};DXGI_PRESENT_PARAMETERS params;
 UINT flags=0,sync=1;bool busy=false,foreign=false,probe=false,nonblocking=false,missing=false;
 if(test=="free-nonblocking" || test=="fg-nonblocking" || test=="error-nonblocking" || test=="composition-nonblocking")nonblocking=true;
 else if(test=="busy-same" || test=="busy-foreign" || test=="busy-probe") {busy=true;nonblocking=true;foreign=test=="busy-foreign";probe=test=="busy-probe";}
 else if(test=="probe-nonblocking"){probe=true;nonblocking=true;}
 else if(test=="probe")probe=true;
 else if(test=="missing"){missing=true;w._real=nullptr;w._real1=nullptr;}
 else Check(test=="normal" || test=="normal-error" || test=="normal-fg","unknown case");
 if(test=="fg-nonblocking" || test=="normal-fg")State::Instance().activeFgOutput=FGOutput::XeFG;
 if(test=="error-nonblocking" || test=="normal-error")native.result=DXGI_ERROR_DEVICE_REMOVED;
 if(test=="composition-nonblocking"){w._composition=true;compositionMissing=true;}
 flags=DXGI_PRESENT_ALLOW_TEARING|(nonblocking?DXGI_PRESENT_DO_NOT_WAIT:0)|(probe?DXGI_PRESENT_TEST:0);
 std::atomic<bool> acquired=false,finished=false;
 std::thread holder;
 if(busy && foreign){holder=std::thread([&]{w._localMutex.lock(99);acquired=true;while(!finished.load())std::this_thread::yield();w._localMutex.unlockThis(99);});while(!acquired.load())std::this_thread::yield();}
 else if(busy)w._localMutex.lock(99);
 MutexSpy::blocks=MutexSpy::tries=MutexSpy::unlocks=0;
 HRESULT result=0;std::string error;
 try{result=p1?w.Present1Impl(sync,flags,&params):w.PresentImpl(sync,flags);}catch(const std::exception& e){error=e.what();}
 const auto blocks=MutexSpy::blocks,tries=MutexSpy::tries,unlocks=MutexSpy::unlocks;
 const auto remaining=w._localMutex.getOwner();
 if(foreign){finished=true;holder.join();}else if(busy)w._localMutex.unlockThis(99);
 Check(error.empty(),error.c_str());
 Check(blocks==(nonblocking||missing?0u:1u),"DO_NOT_WAIT used blocking lock, or normal lock was removed");
 Check(tries==(!busy && nonblocking && !missing?1u:0u),"wrong native try_lock count");
 Check(native.calls==(busy||missing?0u:1u),"native forwarding count incorrect");
 Check(localCalls==(busy||missing||probe||compositionMissing?0u:1u),"incorrect frame preparation count");
 Check(DanielSwapchainInterop::attempts==(busy||missing||probe||compositionMissing?0u:1u),
       "retry must occur once only after real frame admission, never for TEST/busy/missing/composition bypass");
 if(DanielSwapchainInterop::attempts)Check(DanielSwapchainInterop::endpoint==&native,"retry targeted another swapchain");
 Check(result==(missing?DXGI_ERROR_DEVICE_REMOVED:busy?DXGI_ERROR_WAS_STILL_DRAWING:native.result),"HRESULT changed");
 Check(remaining==(busy?99u:0u),"guard released someone else's operation");
 Check(unlocks==(busy||missing?0u:1u),"guard release count incorrect");
 Check(FrameLimit::sleeps==(!nonblocking&&!probe&&!missing&&State::Instance().activeFgOutput==FGOutput::NoFG?1u:0u),"nonblocking/probe slept in FPS limiter, or normal limiter removed");
 Check(MenuOverlayDx::waits==(nonblocking||probe||missing?0u:1u),"nonblocking pacing was invoked");
 if(native.calls){Check(native.lastFlags==flags && native.lastSync==sync,"native arguments changed");Check(native.params==(p1?&params:nullptr),"Present1 parameters lost");}
 std::cout<<"PASS "<<test<<" Present"<<(p1?"1":"")<<'\n';return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
'''

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);args=p.parse_args();args.out.mkdir(parents=True,exist_ok=False)
 root=Path(__file__).resolve().parents[1]
 raw=(root/'OptiScaler/OwnedMutex.h').read_text();mutex=raw[raw.index('class OwnedMutex'):].replace('std::shared_mutex mtx;','MutexSpy mtx;')
 present=function('OptiScaler/wrapped/wrapped_swapchain.cpp','HRESULT WrappedIDXGISwapChain4::PresentImpl(')
 present1=function('OptiScaler/wrapped/wrapped_swapchain.cpp','HRESULT WrappedIDXGISwapChain4::Present1Impl(')
 src=args.out/'nonblocking.cpp';src.write_text(('#include '+repr(str(root/'tests/native_owner103_boundary_fake.h'))+'\n').replace("'",'"')+FIXTURE.replace('// @mutex@',mutex).replace('// @present@',present).replace('// @present1@',present1));exe=args.out/'probe'
 cmd=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-pthread',str(src),'-o',str(exe)]
 build=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
 result={'compile_exit_code':build.returncode,'command':cmd,'compile_output':build.stdout,'source_sha256':{'mutex':hashlib.sha256(raw.encode()).hexdigest(),'PresentImpl':hashlib.sha256(present.encode()).hexdigest(),'Present1Impl':hashlib.sha256(present1.encode()).hexdigest()},'cases':[]}
 if build.returncode:print(build.stdout)
 else:
  for case in ['free-nonblocking','fg-nonblocking','error-nonblocking','composition-nonblocking','busy-same','busy-foreign','busy-probe','probe-nonblocking','probe','missing','normal','normal-error','normal-fg']:
   for entry in ['0','1']:
    run=subprocess.run([str(exe),case,entry],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=10)
    result['cases'].append({'case':case,'Present1':entry=='1','exit_code':run.returncode,'output':run.stdout});print(case,entry,run.returncode,run.stdout.strip())
 (args.out/'results.json').write_text(json.dumps(result,indent=2));return int(build.returncode!=0 or any(c['exit_code'] for c in result['cases']))
if __name__=='__main__':raise SystemExit(main())
