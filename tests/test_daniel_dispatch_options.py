#!/usr/bin/env python3
"""Run real Daniel provider/Common/Dispatch bodies against fake external SDK boundaries.

A failure is an intentional regression signal: Dispatch must not report success
when its required option transaction was rejected. No Windows/GPU/vendor DLL.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def strip_includes(text):
    return re.sub(r'^\s*#(?:include|pragma once).*$', '', text, flags=re.M)


def function(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    repo, out = a.repo.resolve(), a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ngx = repo/'OptiScaler/framegen/nvngx'
    dlssg = repo/'OptiScaler/framegen/dlssg'
    boundary = (repo/'tests/daniel_ngx_bridge.cpp.in').read_text().split('void CheckNoDependentCalls')[0]
    boundary = boundary.replace('struct FakeHost\n{','static std::vector<std::string> diagnosticEvents;\nstruct FakeHost\n{')
    boundary = boundary.replace('struct ID3D12Device { int identity = 1; };', '''struct ID3D12Device {
        int identity=1,references=1;
        unsigned long AddRef(){return ++references;}
        unsigned long Release(){return --references;}
    };''')
    boundary = re.sub(r'Check\(app == h.expectedAppId[\s\S]*?"public core Init argument order/identity changed"\);',
        '''Check(app==h.expectedAppId && path && std::wstring(path)==h.expectedPath && device==&h.device &&
                 info && version==h.expectedVersion,"public Init arguments changed");''', boundary)
    runtime = (repo/'tests/daniel_game_flow.cpp.in').read_text().split('// @PRODUCTION@')[0]
    runtime = runtime.replace('enum class FGNvngxReplacement {None=0,Daniel=6};',
                              'enum class FGNvngxReplacement {None=0,Daniel=6,Custom=100};')
    provider = '\n'.join(strip_includes((ngx/name).read_text()) for name in
                         ['IFGNvngx.h','Nvngx_Daniel.h','Nvngx_Daniel.cpp'])
    common_source = (dlssg/'DLSSG_Common.cpp').read_text()
    common = common_source[common_source.index('feature_version DLSSG_Common::Version()'):
                           common_source.index('void DLSSG_Common::ClearTemporalCamera()')]
    header = (dlssg/'DLSSG_Common.h').read_text()
    for signature in ['PresentedRate::PresentScope BeginPresentObservation()',
                      'std::optional<double> PresentedFps(double now) const',
                      'PresentedRate::Observation PresentedSample(double now) const']:
        body = function(header, signature)
        pos = body.index(signature.split(' ', 1)[1].split('(')[0])
        # Qualify only the final method identifier before the opening parenthesis.
        paren = body.index('(')
        name_start = body.rfind(' ', 0, paren) + 1
        common += '\n' + body[:name_start] + 'DLSSG_Common::' + body[name_start:] + '\n'
    original_test = ast.parse((repo/'tests/test_daniel_present_failure.py').read_text())
    literals = [n.value.value for n in ast.walk(original_test)
                if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                and isinstance(n.value.value, str)
                and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets)]
    assert len(literals) == 1
    fixture = literals[0].split('// @COMMON@')[0]
    fixture = fixture.replace('static inline bool refuseOff=false;',
        'static inline bool refuseOff=false,refuseOn=false,refuseReflex=false,sdkOn=false;\n'
        '    static inline unsigned acceptedCount=0;')
    fixture = fixture.replace(
        'return refuseOff && next.mode==sl::DLSSGMode::eOff ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;',
        'const bool refused=(refuseOff && next.mode==sl::DLSSGMode::eOff) || (refuseOn && next.mode!=sl::DLSSGMode::eOff);\n'
        '        if(!refused){sdkOn=next.mode!=sl::DLSSGMode::eOff;acceptedCount=sdkOn?next.numFramesToGenerate:0;}\n'
        '        return refused ? sl::Result::eErrorInvalidParameter : sl::Result::eOk;')
    fixture = fixture.replace(
        'static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return sl::Result::eOk;};}',
        'static auto ReflexSetOptions(){return +[](const sl::ReflexOptions&){return refuseReflex?sl::Result::eErrorInvalidParameter:sl::Result::eOk;};}')
    fixture = fixture.replace('struct ScopedOptiScalerReflex {};', 'struct ScopedOptiScalerReflex {~ScopedOptiScalerReflex(){}};')
    fixture = fixture.replace('bool IsPaused()const{return paused;}',
                              'bool IsPaused()const{return paused;}\n    bool IsActive()const{return _isActive;}')
    fixture += r'''
#include <map>
#include <shared_mutex>
/* OWNED_MUTEX */
using UINT64=std::uint64_t;
#define LOG_FUNC() ((void)0)
enum class FG_ResourceType {Depth,Velocity,HudlessColor,Distortion};
enum class FG_ResourceValidity {ValidNow,UntilPresentFromDispatch};
struct TestResource {FG_ResourceValidity validity=FG_ResourceValidity::ValidNow;int frameIndex=0;unsigned width=1920,height=1080;};
class DLSSG_Dx12:public DLSSG_Common {
public:
    OwnedMutex Mutex;
    UINT64 _frameCount=20;
    std::atomic<bool> _hudlessFormatPending{};
    bool _guideHolding=false,_guideRetiring=false,_guideOffConfirmed=false;
 struct { void reset(){} } _guideRetireIdle;
    /* GUIDE_PUBLICATION */
    std::map<FG_ResourceType,bool> _resourceReady[4];
    std::map<FG_ResourceType,TestResource> _frameResources[4];
    std::optional<bool> _haveHudless;
    bool _noHudless[4]={true,true,true,true};
    bool _noDistortionField[4]={true,true,true,true};
    unsigned constantsAccepted=0;
    // Dispatch option admission is under test. The input lifetime book is an
    // independent boundary, exercised with actual fences by test_ifg_copy_consumers103.
    struct InputUsesBoundary {
        std::optional<UINT64> prepared;
        void ClearPrepared(){prepared.reset();}
        void Prepared(UINT64 frame){prepared=frame;}
    } _inputUses103;
    UINT64 InputOwner103(UINT64 frame)const{return frame;}
    TestResource mv;
    DLSSG_Dx12(){_resourceReady[0][FG_ResourceType::Depth]=true;_resourceReady[0][FG_ResourceType::Velocity]=true;}
    int GetDispatchIndex(UINT64& frame){frame=_frameCount;return 0;}
    bool IsUsingHudless(int){return false;}
    bool SetResource(TestResource*){return true;}
    TestResource* GetResource(FG_ResourceType,int){return &mv;}
    bool SetConstants(int,UINT64,unsigned,unsigned,sl::FrameToken*&){++constantsAccepted;return true;}
    bool Dispatch(sl::FrameToken*&);
};
'''
    dx_header=(dlssg/'DLSSG_Dx12.h').read_text()
    mutex=(repo/'OptiScaler/OwnedMutex.h').read_text()
    fixture=fixture.replace('/* OWNED_MUTEX */',mutex[mutex.index('class OwnedMutex'):])
    if 'enum class GuidePresentState' in dx_header:
        publication=dx_header[dx_header.index('    enum class GuidePresentState'):dx_header.index('    uint32_t _guideHoldSince')]
        fixture=fixture.replace('/* GUIDE_PUBLICATION */',publication)
    dispatch = function((dlssg/'DLSSG_Dx12.cpp').read_text(), 'bool DLSSG_Dx12::Dispatch(')
    body = r'''
static void Run(const std::string& name) {
    FakeHost host;CallerParameters params;host.expectedCaller=&params;
    firstPresent=true;DanielRuntime::started=true;
    Nvngx_Daniel provider;
    Check(provider.D3D12_Init(host.expectedAppId,host.expectedPath,&host.device,&host.commonInfo,host.expectedVersion)==Success,
          "fixture native Init failed");
    NVSDK_NGX_Handle* handle=nullptr;
    Check(provider.D3D12_CreateFeature(&host.commandList,NVSDK_NGX_Feature_FrameGeneration,&params,&handle)==Success,
          "fixture native Create failed");
    Check(provider.D3D12_EvaluateFeature(&host.commandList,handle,&params,nullptr)==Success,"fixture warm native Evaluate failed");
    DLSSG_Dx12 presenter;
    sl::FrameToken* token=nullptr;
    bool actual=false,expected=true;
    if(name=="healthy-2x-6x") {
        for(int generated=1;generated<=5;++generated) {
            Config::Instance()->FGDLSSGInterpolationCount=generated;
            Check(presenter.Dispatch(token),"healthy Dispatch rejected");
            Check(StreamlineProxy::acceptedCount==unsigned(generated),"healthy multiplier not accepted");
            Check(presenter._framesToInterpolate==generated,"accepted multiplier was not published");
        }
        actual=true;
    } else if(name=="initial-on-rejected") {
        StreamlineProxy::refuseOn=true;expected=false;
        actual=presenter.Dispatch(token);
        Check(presenter._framesToInterpolate==-1 && presenter.constantsAccepted==0,
              "rejected initial enable published a count or constants");
    } else if(name=="multiplier-change-rejected") {
        Check(presenter.Dispatch(token),"initial 2x Dispatch failed");
        Config::Instance()->FGDLSSGInterpolationCount=5;
        StreamlineProxy::refuseOn=true;expected=false;
        actual=presenter.Dispatch(token);
        Check(presenter._framesToInterpolate==1 && presenter.constantsAccepted==1,
              "rejected multiplier replaced the last accepted count or submitted constants");
    } else if(name=="reflex-rejected") {
        StreamlineProxy::refuseReflex=true;expected=false;
        actual=presenter.Dispatch(token);
        Check(presenter._framesToInterpolate==-1 && !StreamlineProxy::sdkOn,
              "partial Reflex failure left interpolation on or published its count");
    } else if(name=="partial-options-off-refused") {
        StreamlineProxy::refuseReflex=StreamlineProxy::refuseOff=true;expected=false;
        actual=presenter.Dispatch(token);
        Check(!presenter.DanielPresentSafe(),"failed off authorized native Present after partial options");
        StreamlineProxy::refuseReflex=StreamlineProxy::refuseOff=false;
        Check(presenter.PrepareDanielPresentation() && !StreamlineProxy::sdkOn,
              "pending off could not be retried");
    } else if(name=="guide-recovery-on-rejected") {
        presenter._guideHolding=true;
        StreamlineProxy::refuseOn=true;expected=false;
        actual=presenter.Dispatch(token);
    } else if(name=="busy-options") {
        std::promise<void> entered,release;auto ready=entered.get_future();auto resume=release.get_future();
        StreamlineProxy::duringOn=[&]{entered.set_value();resume.wait();};
        bool other=false;
        std::thread setter([&]{other=presenter.TrySetOptions(true);});ready.wait();
        expected=false;actual=presenter.Dispatch(token);
        release.set_value();setter.join();
        Check(!other,"overlapping error pause failed to invalidate the in-flight setter");
        Check(!presenter.DanielPresentSafe() && presenter._framesToInterpolate==-1,
              "in-flight rejected options authorized Present or published a count");
        Check(presenter.PrepareDanielPresentation() && !StreamlineProxy::sdkOn,
              "pending disable did not resolve at a public boundary");
    } else if(name=="native-failure-before-options" || name=="native-failure-during-guide-recovery") {
        presenter._guideHolding=name=="native-failure-during-guide-recovery";
        DanielEvaluationHealth::Observe(NVSDK_NGX_Result_FAIL_PlatformError);
        expected=false;actual=presenter.Dispatch(token);
        Check(presenter.constantsAccepted==0 && !StreamlineProxy::sdkOn && presenter._framesToInterpolate==-1,
              "successful fallback off was mistaken for a successful on dispatch");
        Check(presenter._guideHolding==(name=="native-failure-during-guide-recovery"),
              "blocked dispatch changed guide recovery ownership");
    } else if(name=="retry-after-rejection") {
        StreamlineProxy::refuseOn=true;
        presenter.Dispatch(token);
        StreamlineProxy::refuseOn=false;
        presenter.Activate();
        actual=presenter.Dispatch(token);
        Check(StreamlineProxy::options.size()==3 && StreamlineProxy::acceptedCount==1,"failed options were cached or reactivation failed");
    } else throw std::runtime_error("unknown case");
    std::cout<<"case="<<name<<" dispatch_actual="<<actual<<" dispatch_expected="<<expected
        <<" constants_accepted="<<presenter.constantsAccepted
        <<" requested_generated="<<presenter._framesToInterpolate
        <<" sdk_accepted_generated="<<StreamlineProxy::acceptedCount
        <<" sdk_on="<<StreamlineProxy::sdkOn
        <<" sdk_calls="<<StreamlineProxy::options.size()
        <<" present_safe="<<presenter.DanielPresentSafe()<<'\n';
    Check(presenter._inputUses103.prepared.has_value()==actual,
          "rejected dispatch published stale input preparation");
    if(actual)Check(*presenter._inputUses103.prepared==presenter._frameCount,
                    "accepted dispatch published another input frame");
    Check(provider.D3D12_ReleaseFeature(handle)==Success,"fixture release failed");
    Check(provider.D3D12_Shutdown()==Success,"fixture shutdown failed");
    Check(actual==expected,"Dispatch reported success after a required option transaction was refused");
}
int main(int argc,char**argv){try{if(argc!=2)return 2;Run(argv[1]);return 0;}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
'''
    source = out/'dispatch_options.cpp'
    source.write_text(boundary+runtime+provider+fixture+common+'\n'+dispatch+'\n'+body)
    binary = out/'dispatch_options'
    command=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
             '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
             '-I'+str(repo),'-I'+str(repo/'OptiScaler'),'-I'+str(repo/'external/nvngx_dlss_sdk'),'-I'+str(repo/'external/streamline'),str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    records=[]
    cases=['healthy-2x-6x','initial-on-rejected','multiplier-change-rejected','reflex-rejected',
           'guide-recovery-on-rejected','busy-options','retry-after-rejection','partial-options-off-refused','native-failure-before-options','native-failure-during-guide-recovery']
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for case in cases:
            run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=20,
                               env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0','LSAN_OPTIONS':'detect_leaks=0'})
            row=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr)
            records.append(row)
            (out/(case+'.log')).write_text(row['output'])
            print(case,run.returncode,row['output'].strip(),flush=True)
    paths=[ngx/name for name in ['IFGNvngx.h','Nvngx_Daniel.h','Nvngx_Daniel.cpp','DanielProviderSession.h','DanielNgxBridge.h','DanielEvaluationHealth.h']]+[dlssg/'DLSSG_Common.cpp',dlssg/'DLSSG_Common.h',dlssg/'DLSSG_Dx12.cpp']
    report=dict(compile_exit_code=compiled.returncode,command=command,cases=records,
        production_sha256={str(x.relative_to(repo)):hashlib.sha256(x.read_bytes()).hexdigest() for x in paths},
        dispatch_sha256=hashlib.sha256(dispatch.encode()).hexdigest(),
        windows_executed=False,gpu_executed=False,real_host_executed=False,
        scope='Unmodified production Daniel provider/bridge/session + complete Common option bodies + complete D3D12 Dispatch. Runtime, exported NGX/Streamline calls, graphics objects, dispatch selection, SetResource and SetConstants are controlled boundaries.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(compiled.returncode) or any(x['exit_code'] for x in records))

if __name__=='__main__':raise SystemExit(main())
