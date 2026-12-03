#!/usr/bin/env python3
"""Exercise exact XeFG nonblocking hook and suppression bodies with real locks.

Catches blocking/foreign-operation-label admission and mutation before admission.
DXGI forwarding, source qualification and the XeFG SDK are controlled boundaries;
no native Windows, vendor runtime or GPU execution is claimed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


FIXTURE = r'''
#include "tests/host_progress_boundary_stub.h"
#include "tests/fg_lifecycle_boundary103.h"
#include "OptiScaler/framegen/xefg/XeFGPresentObservation.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <future>
#include <iostream>
#include <shared_mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include "OptiScaler/framegen/xefg/XeFGCutContinuity.h"
#include <vector>
#define LOG_WARN(...) ((void)0)
// @mutex@
using UINT=unsigned;using HRESULT=std::int32_t;
constexpr HRESULT S_OK=0,DXGI_ERROR_WAS_STILL_DRAWING=static_cast<HRESULT>(0x887a000au),
                  DXGI_ERROR_DEVICE_REMOVED=static_cast<HRESULT>(0x887a0005u);
constexpr UINT DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8,DXGI_PRESENT_ALLOW_TEARING=512;
constexpr unsigned BUFFER_COUNT=4;
using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS=-9, XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
struct DXGI_PRESENT_PARAMETERS { int marker=91; };
struct IDXGISwapChain {
    unsigned calls=0,lastSync=0,lastFlags=0;
    IDXGISwapChain* identity=this; bool failIdentity=false;
    HRESULT QueryInterface(IDXGISwapChain** out){*out=failIdentity?nullptr:identity;return failIdentity?-1:S_OK;}
    void Release(){}
    const DXGI_PRESENT_PARAMETERS* lastParameters=nullptr;
    HRESULT result=S_OK;
};
using IDXGISwapChain1=IDXGISwapChain;
using IUnknown=IDXGISwapChain;
#define IID_PPV_ARGS(out) out
std::function<void()> nativeCallback;
HRESULT o_FGSCPresent(IDXGISwapChain* sc,UINT sync,UINT flags) {
    if(nativeCallback)nativeCallback();
    ++sc->calls;sc->lastSync=sync;sc->lastFlags=flags;sc->lastParameters=nullptr;return sc->result;
}
HRESULT o_FGSCPresent1(IDXGISwapChain1* sc,UINT sync,UINT flags,const DXGI_PRESENT_PARAMETERS* p) {
    if(nativeCallback)nativeCallback();
    ++sc->calls;sc->lastSync=sync;sc->lastFlags=flags;sc->lastParameters=p;return sc->result;
}
template<class T>struct Setting {T value{};T value_or_default()const{return value;}};
struct Config {Setting<bool> FGUseMutexForSwapchain{true};static Config* Instance(){static Config c;return &c;}};
enum class FGInput {Upscaler,ForceXeLL};
enum class SwapchainInteropApi { None, Dx11wDx12 };
namespace Util {bool IsDx9BridgeHost(){return false;}}
enum class FGOutput {NoFG,XeFG,DLSSG,FSRFG};
enum class FGNvngxReplacement {None,Daniel,Custom};
struct IFGFeature {OwnedMutex Mutex;bool prepared=false; virtual bool Present(){return prepared;} virtual ~IFGFeature()=default;};
struct State {
    FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
    FGInput activeFgInput=FGInput::Upscaler; bool isShuttingDown=false,fgChanged=false;FGOutput activeFgOutput=FGOutput::XeFG;IFGFeature* currentFG=nullptr;
    IDXGISwapChain* currentFGSwapchain=nullptr;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    struct SL {bool modern=false;bool modernRoute(){return modern;} void modernSkipPresent(IFGFeature*){}
        bool modernDebugPresent(IFGFeature*,IDXGISwapChain*,bool){return false;}
        void modernEndPresent(IFGFeature*,bool){}
        bool modernPresent(IFGFeature* fg){return fg->Present();}} slFGInputs;
    static State& Instance(){static State s;return s;}
};
namespace MenuOverlayDx {unsigned discarded=0;void DiscardFrameGenerationTiming(){++discarded;}}
struct XeFG_Dx12:IFGFeature {
    struct PresentSource {std::uintptr_t owner=0;std::uint64_t epoch=0;bool foreign=false;explicit operator bool()const{return owner && epoch;}};
    // This admission fixture has no registered SDK swapchain entry. Its native
    // owner/role boundary is tested by test_xefg_shared_owner104 instead.
    xefg::NativePresentKey SdkPresentKey(IDXGISwapChain*)const{return {};}
    bool IsSdkPresentEntry(IDXGISwapChain*,const PresentSource&,const xefg::NativePresentKey&)const{return false;}
    std::uintptr_t _presentOwnerIdentity=0;std::uint64_t _admissionEpoch=1;
    static std::uintptr_t PresentOwnerIdentity(IUnknown*);
    struct Slot {struct Key{std::uint64_t sourceSerial=0;}key;};
    bool _generationOff=false,_presentPrepared=true,_admissionFailed=false,_interpolationFailed=false,
         _admissionSuppressed=false,_admissionRejected=true;
    std::atomic<unsigned> _lastPresentedFrames{3};
    void* _swapChainContext=reinterpret_cast<void*>(1);
    std::uint64_t _probeCompleteSerial=9,_suppressedThrough=0,_frameCount=10;
    std::array<Slot,BUFFER_COUNT> _admissionSlots{};
    std::array<std::vector<int>,BUFFER_COUNT> _resourceReady{};
    std::array<bool,BUFFER_COUNT> _noUi{},_noHudless{};
    PresentSource QualifyPresentSource(IDXGISwapChain*) const;
    enum class SdkGeneration { Off, On, LatencyOnly, Uncertain }; std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::Off};
    xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess;auto GenerationAccess(){return &_generationAccess;} xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
    std::atomic<bool> _destroyCallInProgress{false}; bool _swapchainDestroyUncertain=false;
    bool PresentSafe(bool) const; xefg::PresentObservation observation; auto Observation(){return &observation;}
    void SetGenerationOff(bool);bool RearmAdmission();
    bool SuppressAdmission();void SkipPresentAdmission();
    void NoteAdmissionFailure(int,const char*){} // 1.1.7.2 recovery record (tested by test_xefg_admission_recovery1172)
};
namespace XeFGProxy {
    XeFG_Dx12* observed=nullptr;unsigned calls=0;bool heldByCaller=false;int sdkResult=0;
    bool available=true, allowEnable=false;
    int Disable(void* context,bool enabled) {
        ++calls;heldByCaller=observed->Mutex.isOwnedByCurrentThread();
        if(context!=observed->_swapChainContext || (enabled && !allowEnable))throw std::runtime_error("wrong SDK request");
        return sdkResult;
    }
    auto SetEnabled(){return available?&Disable:nullptr;}
}
// @identity@
// @qualify@
// @set@
// @safe@
// @suppress@
// @skip@
unsigned _lastPresentFlags=0;
struct FGHooks {static HRESULT FGPresent(IDXGISwapChain*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);};
// DLSSG ownership/format guards have their own production-body suite. These
// XeFG-only cases must never enter that provider branch.
template<class Forward> HRESULT ForwardDlssgDisplay(IDXGISwapChain*,Forward forward,const void* = nullptr,bool=false){
    if(State::Instance().activeFgOutput==FGOutput::DLSSG)std::abort();
    return forward();
}
// @hook@
void Check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
int main(int argc,char** argv){try{
    Check(argc==4,"case, Present1 and config required");
    const std::string name=argv[1];const bool present1=std::string(argv[2])=="1";
    const bool configured=std::string(argv[3])=="1";
    const bool foreign=name=="foreign-555" || name=="foreign-2" || name=="busy-probe" || name=="foreign-source";
    const bool same=name=="same-555" || name=="same-2";
    const bool probe=name=="busy-probe" || name=="probe";
    const bool unowned=name=="foreign-source" || name=="no-provider";
    const bool reject=(foreign || same) && !probe && !unowned;
    const unsigned operation=name=="foreign-2" || name=="same-2"?2:555;
    XeFG_Dx12 fg;IDXGISwapChain sc;DXGI_PRESENT_PARAMETERS params;
    State::Instance().currentFG=name=="no-provider"?nullptr:&fg;
    Config::Instance()->FGUseMutexForSwapchain.value=configured;
    IDXGISwapChain other;fg._presentOwnerIdentity=reinterpret_cast<uintptr_t>(name=="foreign-source"?&other:&sc);XeFGProxy::observed=&fg;
    if(name=="free") nativeCallback=[&]{if(!fg.Mutex.isOwnedByCurrentThread())throw std::runtime_error("lost lease before native Present");};
    if(name=="native-error")sc.result=DXGI_ERROR_DEVICE_REMOVED;
    if(name=="suppression-error")XeFGProxy::sdkResult=1;
    for(unsigned i=0;i<BUFFER_COUNT;++i){fg._admissionSlots[i].key.sourceSerial=20+i;fg._resourceReady[i]={1,2};}
    const UINT flags=DXGI_PRESENT_DO_NOT_WAIT|DXGI_PRESENT_ALLOW_TEARING|(probe?DXGI_PRESENT_TEST:0);
    std::promise<void> held,release,started;
    auto heldFuture=held.get_future(),releaseFuture=release.get_future(),startedFuture=started.get_future();
    std::thread holder;
    if(foreign){holder=std::thread([&]{fg.Mutex.lock(operation);held.set_value();releaseFuture.wait();fg.Mutex.unlockThis(operation);});heldFuture.wait();}
    std::string error;
    auto task=std::async(std::launch::async,[&]{
        if(same)fg.Mutex.lock(operation);
        started.set_value();HRESULT result=0;
        try{result=FGHooks::FGPresent(&sc,1,flags,present1?&params:nullptr);}catch(const std::exception& e){error=e.what();}
        if(same){Check(fg.Mutex.isOwnedByCurrentThread() && fg.Mutex.getOwner()==operation,"reentrant call released outer lease");fg.Mutex.unlockThis(operation);}
        return result;
    });
    startedFuture.wait();
    const bool waited=task.wait_for(std::chrono::milliseconds(150))!=std::future_status::ready;
    if(foreign){release.set_value();holder.join();}
    const auto result=task.get();
    const HRESULT expected=(reject || name=="suppression-error")?DXGI_ERROR_WAS_STILL_DRAWING:sc.result;
    const bool mutation=!reject && !probe && !unowned;
    std::cout<<"case="<<name<<" Present1="<<present1<<" configured="<<configured
             <<" waited="<<waited<<" native_calls="<<sc.calls<<" sdk_calls="<<XeFGProxy::calls
             <<" sdk_guarded="<<XeFGProxy::heldByCaller<<" discarded="<<MenuOverlayDx::discarded
             <<" result="<<std::hex<<static_cast<std::uint32_t>(result)<<std::dec<<'\n';
    Check(error.empty(),error.c_str());
    Check(!waited,"DO_NOT_WAIT waited for the provider mutex");
    Check(result==expected,"wrong result for nonblocking admission");
    Check(sc.calls==((reject || name=="suppression-error")?0u:1u),"rejected call reached native Present");
    Check(XeFGProxy::calls==(mutation?1u:0u),"rejected/probe/foreign call changed SDK admission");
    Check(MenuOverlayDx::discarded==(mutation?1u:0u),"rejected/probe/foreign call consumed timing");
    if(mutation)Check(XeFGProxy::heldByCaller,"provider mutation without current-thread lease");
    else{
        Check(fg._presentPrepared && fg._lastPresentedFrames.load()==3 && !fg._admissionSuppressed,"rejected call consumed prepared frame");
        Check(fg._admissionSlots[0].key.sourceSerial==20 && fg._resourceReady[0].size()==2,"rejected call cleared guides");
    }
    Check(fg.Mutex.getOwner()==0,"provider lease leaked");
    if(sc.calls){Check(sc.lastFlags==flags && sc.lastSync==1,"native arguments changed");Check(sc.lastParameters==(present1?&params:nullptr),"Present1 parameters changed");}
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = [repo / p for p in ["OptiScaler/OwnedMutex.h", "OptiScaler/hooks/FG_Hooks.cpp", "OptiScaler/framegen/xefg/XeFG_Dx12.cpp"]]
    raw_mutex, hook, provider = [p.read_text() for p in paths]
    prefix = hook[hook.index("HRESULT FGHooks::FGPresent("):]
    prefix = prefix[:prefix.index("    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;")] + '    throw std::runtime_error("unexpected non-XeFG path");\n}\n'
    bodies = {
        "mutex": raw_mutex[raw_mutex.index("class OwnedMutex"):],
        "hook": prefix,
        "identity": function(provider,"std::uintptr_t XeFG_Dx12::PresentOwnerIdentity("),
        "qualify": function(provider,"XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource("),
        "set": function(provider,"xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled("),
        "safe": function(provider,"bool XeFG_Dx12::PresentSafe("),
        "suppress": function(provider, "bool XeFG_Dx12::SuppressAdmission()"),
        "skip": function(provider, "void XeFG_Dx12::SkipPresentAdmission()"),
    }
    source = FIXTURE
    for key, body in bodies.items():
        source = source.replace(f"// @{key}@", body)
    cpp, binary = out / "admission.cpp", out / "admission"
    cpp.write_text(source)
    command = ["g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", "-pthread", "-I", str(repo), str(cpp), "-o", str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    names = ["free", "foreign-555", "foreign-2", "same-555", "same-2", "busy-probe", "probe", "foreign-source", "no-provider", "native-error", "suppression-error"]
    rows = []
    if build.returncode:
        print(build.stderr)
    else:
        for name in names:
            for entry in ["0", "1"]:
                for configured in ["0", "1"]:
                    try:
                        run = subprocess.run([str(binary), name, entry, configured], capture_output=True, text=True, timeout=5, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "LSAN_OPTIONS": "detect_leaks=0"})
                        row = dict(case=name, present1=entry=="1", configured=configured=="1", exit_code=run.returncode, output=run.stdout+run.stderr)
                    except subprocess.TimeoutExpired:
                        row = dict(case=name, present1=entry=="1", configured=configured=="1", exit_code=124, output="timeout after five seconds")
                    rows.append(row)
                    (out / f"{name}-{entry}-{configured}.log").write_text(row["output"])
                    print(name, entry, configured, row["exit_code"], row["output"].strip(), flush=True)
    report = dict(compile_exit_code=build.returncode, command=command, cases=rows,
        production_sha256={str(p.relative_to(repo)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        extracted_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in bodies.items()},
        scope=__doc__, native_windows_executed=False, physical_gpu_executed=False, vendor_host_executed=False)
    (out / "results.json").write_text(json.dumps(report, indent=2)+"\n")
    return int(bool(build.returncode) or len(rows)!=len(names)*4 or any(r["exit_code"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
