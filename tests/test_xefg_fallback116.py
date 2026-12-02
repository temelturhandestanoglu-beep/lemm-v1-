#!/usr/bin/env python3
"""Exercise actual XeFG initialization, FG creation and DXGI fallback code on CPU."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

BASE = 'b885f390ef6a8266ad364555c2e809855eb46ef7'

def body(source, signature):
    start = source.index(signature)
    opening = source.index('{', start)
    level, end = 1, opening + 1
    while level:
        level += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

def change(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('Fixture boundary anchor count differs: '+old[:90])
    return text.replace(old, new, 1)

def generate(repo, ref):
    def read(path):
        return subprocess.check_output(['git','-C',str(repo),'show',ref+':'+path]).decode() if ref else (repo/path).read_text()
    # Use a fixed existing boundary definition in both binaries. Production
    # functions still come from the requested revision or candidate checkout.
    legacy = ast.parse(subprocess.check_output(['git','-C',str(repo),'show',BASE+':tests/test_xefg_lifecycle_failures.py']).decode())
    expression = next(n.value for n in legacy.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='stub' for t in n.targets))
    stub = eval(compile(ast.Expression(expression),'<existing CPU boundary>','eval'), {'a':SimpleNamespace(repo=repo)})
    stub = change(stub, 'class XeFG_Dx12{public:', 'class XeFG_Dx12{public:xefg::MemoryTelemetry _memoryTelemetry;')
    stub = change(stub, '#define LOG_WARN(...)', '#define LOG_WARN(...) RecordWarning(__VA_ARGS__)')
    stub = change(stub, '#define LOG_ERROR(...)', '#define LOG_ERROR(...) RecordError(__VA_ARGS__)')
    stub = change(stub, '#define DONT_USE_XMX', '#define DONT_USE_XMX\n#include <map>\n#include <sstream>\n#include <cstring>\n#define SUCCEEDED(x) ((x)>=0)\n#define STDMETHODCALLTYPE\n#define __stdcall\nstd::vector<std::string> warningRows;\ntemplate<class... T>void RecordWarning(const char* text,T&&... args){std::ostringstream out;out<<text;((out<<" "<<args),...);warningRows.push_back(out.str());}')
    stub += '\nnamespace magic_enum{template<class T>const char* enum_name(T){return "SDK boundary";}}\nstd::vector<std::string> errorRows;template<class... T>void RecordError(const char* text,T&&... args){std::ostringstream out;out<<text;((out<<" "<<args),...);errorRows.push_back(out.str());}\n'
    stub = change(stub, 'struct ID3D12Device{};struct IDXGIFactory2{};\nstruct IDXGIFactory{int QueryInterface(void** out){static IDXGIFactory2 f;*out=&f;return 0;}};',
        'struct ID3D12Device{};struct IDXGIFactory2;struct IDXGIFactory{int QueryInterface(void** out);};struct IDXGIFactory2:IDXGIFactory{};int IDXGIFactory::QueryInterface(void** out){*out=static_cast<IDXGIFactory2*>(this);return 0;}\nstruct DXGI_SWAP_CHAIN_DESC;')
    stub = change(stub, 'struct IDXGISwapChain:IUnknown{int resizes=0;', 'struct IDXGISwapChain:IUnknown{int id=0;bool alive=true;HWND hwnd=nullptr;UINT flags=0;int effect=0;HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC*);HRESULT QueryInterface(void**){return E_NOINTERFACE;}int resizes=0;')
    stub = change(stub, 'struct ID3D12CommandQueue:IUnknown', 'HRESULT IDXGISwapChain::GetDesc(DXGI_SWAP_CHAIN_DESC* out){*out={};out->OutputWindow=hwnd;out->Flags=flags;out->SwapEffect=effect;return S_OK;}\nconstexpr HRESULT E_NOTIMPL=static_cast<HRESULT>(0x80004001u),E_ACCESSDENIED=static_cast<HRESULT>(0x80070005u),E_OUTOFMEMORY=static_cast<HRESULT>(0x8007000eu),DXGI_ERROR_UNSUPPORTED=static_cast<HRESULT>(0x887a0004u);\nconstexpr UINT DXGI_SWAP_CHAIN_FLAG_ALLOW_MODE_SWITCH=2,DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING=2048;\nstruct ID3D12CommandQueue:IUnknown')
    stub = change(stub, 'Option<bool> DlssNrPresent,', 'Option<bool> FGXeFGForceBorderless,OverrideVsync,DlssNrPresent,')
    stub = change(stub, 'bool fgChanged=false,', 'IDXGISwapChain* currentWrappedSwapchain=nullptr;IDXGISwapChain* currentRealSwapchain=nullptr;ID3D12CommandQueue* currentCommandQueue=nullptr;bool SCExclusiveFullscreen=false,SCAllowTearing=false,realExclusiveFullscreen=false,skipDxgiLoadChecks=false;UINT SCLastFlags=0;float screenWidth=0,screenHeight=0;bool fgChanged=false,')
    stub = change(stub, 'namespace XeFGProxy{', 'std::function<int(void*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,ID3D12CommandQueue*,IDXGIFactory2*)> sdkInit;\nstd::function<void(void*)> sdkDestroy;std::function<int(void*,void**)> sdkPtr;\nnamespace XeFGProxy{')
    stub = change(stub, 'int DestroyImpl(void*){++destroyCalls;events.push_back("destroy");if(insideDestroy)insideDestroy();return destroyResult;}', 'int DestroyImpl(void* context){++destroyCalls;events.push_back("destroy");if(insideDestroy)insideDestroy();if(sdkDestroy)sdkDestroy(context);return destroyResult;}')
    stub = change(stub, 'int Init(void*,HWND,DXGI_SWAP_CHAIN_DESC1*,DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,ID3D12CommandQueue*,IDXGIFactory2*,xefg_swapchain_d3d12_init_params_t*){++initCalls;events.push_back("init");return initResult;}', 'int Init(void* context,HWND hwnd,DXGI_SWAP_CHAIN_DESC1* desc,DXGI_SWAP_CHAIN_FULLSCREEN_DESC* fs,ID3D12CommandQueue* queue,IDXGIFactory2* factory,xefg_swapchain_d3d12_init_params_t*){++initCalls;events.push_back("init");return sdkInit(context,hwnd,desc,fs,queue,factory);}')
    stub = change(stub, 'int Ptr(void*,void** out){static IDXGISwapChain1 proxy;*out=&proxy;return ptrResult;}', 'int Ptr(void* context,void** out){events.push_back("getptr");return sdkPtr(context,out);}')
    stub = change(stub, 'struct BridgeFGCreationScope{bool acquired=true;};struct ScopedSkipDxgiLoadChecks{};', 'struct BridgeFGCreationScope{bool acquired=true;};struct ScopedSkipDxgiLoadChecks{bool old=State::Instance().skipDxgiLoadChecks;ScopedSkipDxgiLoadChecks(){State::Instance().skipDxgiLoadChecks=true;}~ScopedSkipDxgiLoadChecks(){State::Instance().skipDxgiLoadChecks=old;}};')
    stub = change(stub, 'static void SetFGSwapchain(IDXGISwapChain*,HWND){}', 'static inline IDXGISwapChain* _dx12InteropPresentSC=nullptr;static inline HWND _dx12InteropPresentHwnd=nullptr;static void HookFGSwapchain(IDXGISwapChain*){};static void SetFGSwapchain(IDXGISwapChain*,HWND);')
    stub += '\nbool RegisterFGLifecycleOwner(IDXGISwapChain*){return true;}\nnamespace DlssNr::LegacyFrame{void CreatedColor(IDXGISwapChain*){}}\n'
    header = repo/'OptiScaler/diagnostics/XeFgFallback116.h'
    if header.exists() and not ref:
        stub = '#include "'+str(header)+'"\n'+stub
    source = read('OptiScaler/framegen/xefg/XeFG_Dx12.cpp')
    names = ['bool XeFG_Dx12::CanEnterSwapchainFactory(', 'bool XeFG_Dx12::PrepareSwapchainInitialization()', 'bool XeFG_Dx12::CreateSwapchainContext(', 'bool XeFG_Dx12::DestroySwapchainContext()', 'bool XeFG_Dx12::Shutdown()', 'bool XeFG_Dx12::TryDeactivate()', 'bool XeFG_Dx12::CreateSwapchainInternal(', 'bool XeFG_Dx12::CreateSwapchain1Internal(', 'void XeFG_Dx12::PublishTelemetryFailure(', 'void XeFG_Dx12::ResetPresentState()', 'void XeFG_Dx12::ClearPublishedContext()', 'void XeFG_Dx12::ResetPublishedState()', 'std::uintptr_t XeFG_Dx12::PresentOwnerIdentity(', 'XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource(', 'XeFG_Dx12::PresentTicket XeFG_Dx12::CapturePresentTicket(const PresentSource&', 'bool XeFG_Dx12::QualifyPresentReceipt(', 'bool XeFG_Dx12::CanRestoreRetainedSwapchain()', 'bool XeFG_Dx12::RebindRetainedSwapchain(', 'bool XeFG_Dx12::OpenAdmissionSlot(', 'std::optional<xefg::FrameKey> XeFG_Dx12::BindSourceFrame(', 'xefg::ColorRect XeFG_Dx12::DisplayRegion(']
    definitions = body(source,'xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(')+'\n'+'\n'.join(body(source,n) for n in names)
    base = read('OptiScaler/framegen/IFGFeature_Dx12.cpp')
    definitions += '\n'+'\n'.join(body(base,'bool IFGFeature_Dx12::'+entry+'(').replace('IFGFeature_Dx12::','XeFG_Dx12::',1) for entry in ('CreateSwapchain','CreateSwapchain1'))
    hooks = read('OptiScaler/hooks/FG_Hooks.cpp')
    definitions += '\n'+'\n'.join(body(hooks,n) for n in ['HRESULT FGHooks::CreateSwapChain(','HRESULT FGHooks::CreateSwapChainForHwnd(','bool FGHooks::IsSecondWindow(','void FGHooks::SetFGSwapchain('])
    factory = read('OptiScaler/hooks/DxgiFactory_Hooks.cpp')
    outer, members = [], []
    for index, name in enumerate(('CreateSwapChain','CreateSwapChainForHwnd')):
        function = body(factory,'HRESULT DxgiFactoryHooks::'+name+'(')
        signature = function[:function.index('{')].strip()
        members.append('static '+signature.replace('DxgiFactoryHooks::','')+';')
        start = function.index('    if (State::Instance().activeFgOutput == FGOutput::XeFG')
        end = function.index(';',function.index('    State::Instance().realExclusiveFullscreen =',start))+1
        begin_fg = function.index('        if (!_skipFGSwapChainCreation)',function.index('        // Create FG SwapChain'))
        fg = body(function[begin_fg:],'if (!_skipFGSwapChainCreation)')
        tail = function[function.index('    HRESULT result = E_FAIL;',end):]
        # The seam supplies a valid native D3D12 queue and copied game descriptors;
        # complete creation, skip-scope, success-return and native fallback blocks are real source.
        setup = ('DXGI_SWAP_CHAIN_DESC localDesc=*pDesc;bool sizeToWindow=false;' if index==0 else 'DXGI_SWAP_CHAIN_DESC1 localDesc=*pDesc;DXGI_SWAP_CHAIN_FULLSCREEN_DESC localFullscreenDesc{};if(pFullscreenDesc)localFullscreenDesc=*pFullscreenDesc;bool firstCall=false;')
        outer.append(signature+'\n{\n'+setup+'IUnknown* real=pDevice;HRESULT FGSCResult=E_NOTIMPL;\n'+function[start:end]+'\n'+fg+'\n'+tail)
    menu=read('OptiScaler/menu/menu_common.cpp')
    notification=body(menu,'if (Lemmylevni::XeFgFallback116::TakeNotification())') if 'if (Lemmylevni::XeFgFallback116::TakeNotification())' in menu else ''
    start=menu.index('            static Lemmylevni::StatusLine::State statusLineState;')
    status=menu[start:menu.index('            if (!dlssgRatePart.empty())',start)]
    ui='''
#include "'''+str(repo/'OptiScaler/menu/LemmylevniStatusLine.h')+'''"
#include "'''+str(repo/'OptiScaler/framegen/lifecycle/FrameBundle.h')+'''"
enum class ImGuiToastType{Warning};
struct ImGuiToast{ImGuiToastType type;int duration;std::string content;};
std::vector<ImGuiToast> toasts;
namespace ImGui{void InsertNotification(ImGuiToast toast){toasts.push_back(std::move(toast));}}
namespace DlssNr::AmdBridge {
struct UiSnapshot{unsigned context=1;bool usingF5=true,mfgEligible=true;struct{FrameLifecycle::MotionSource source=FrameLifecycle::MotionSource::Ffx;}estimate;};
UiSnapshot LegacyGuideStatus(){return {};}std::string MochizukiMemoryWarning(){return {};}
}
void RenderNotificationFrame(){'''+notification+'''}
std::string RenderStatus(bool enabled){
    struct UiConfig{Option<bool>LemmylevniStatusLine,DlssNrEnabled;Option<unsigned>LegacyFlowEngine;};
    UiConfig settings;settings.LemmylevniStatusLine.current=enabled;auto* config=&settings;const double now=1000;
    struct Line{std::string text;};std::vector<Line>lines;
'''+status+'''
    return lines.empty()?std::string{}:lines.front().text;
}
'''
    boundary=(Path(__file__).with_name('xefg_fallback116.cpp.in')).read_text()
    unit = stub+boundary.replace('// @FACTORY_DECLARATIONS@','struct DxgiFactoryHooks{'+''.join(members)+'};').replace('// @PRODUCTION@',definitions+'\n'+'\n'.join(outer)).replace('// @UI_BOUNDARIES@',ui)
    return unit,hashlib.sha256((definitions+'\n'+'\n'.join(outer)+'\n'+notification+'\n'+status).encode()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--ref')
    p.add_argument('--baseline-results',type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    unit,digest=generate(a.repo,a.ref);source=a.out/'fixture.cpp';binary=a.out/'fixture';source.write_text(unit)
    command=['c++','-std=c++20','-O0','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie']
    for path in ('framegen/xefg/XeFGMemoryTelemetry.h', 'framegen/xefg/XeFGPresentObservation.h',
                 'framegen/xefg/XeFGCutContinuity.h', 'misc/StageTiming103.h'):
        command+=['-include',str(a.repo/'OptiScaler'/path)]
    command += [str(source),'-o',str(binary)]
    compiled=subprocess.run(command,text=True,capture_output=True);(a.out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    if compiled.returncode:
        print('COMPILE FAILURE; not product RED');print('\n'.join(compiled.stderr.splitlines()[:35]));return 2
    results=[]
    for route in ('legacy','hwnd'):
        for case in ('init','ptr','destroy-failed','fallback-hresult','b2','selective-state','session','success'):
            r=subprocess.run([str(binary),route,case],text=True,capture_output=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0'),timeout=20)
            output=r.stdout+r.stderr;(a.out/(route+'-'+case+'.log')).write_text(output)
            results.append(dict(name=route+'-'+case,exit=r.returncode,output=output));print(route,case,r.returncode,output.strip())
    if not a.ref:
        baseline=a.baseline_results
        if baseline is None:
            prior=a.out/'baseline'
            command_baseline=['python3','-B',str(Path(__file__).resolve()),'--repo',str(a.repo),'--ref',BASE,'--out',str(prior)]
            red=subprocess.run(command_baseline,text=True,capture_output=True)
            (a.out/'baseline.log').write_text(red.stdout+red.stderr)
            if red.returncode!=1:
                raise RuntimeError('Pinned baseline must compile and reproduce product RED: '+red.stdout[-4000:]+red.stderr[-4000:])
            baseline=prior/'results.json'
        prior=json.loads(baseline.read_text())
        if prior['ref']!=BASE or prior['failed']==0:
            raise RuntimeError('Wrong baseline or no product RED')
        for route in ('legacy','hwnd'):
            red_case=next(x for x in prior['results'] if x['name']==route+'-init')
            if red_case['exit']!=1 or 'RESULT hr=0x80070005 destroy=0' not in red_case['output']:
                raise RuntimeError('Pinned '+route+' RED did not reproduce the occupied-window failure')
        for route in ('legacy','hwnd'):
            name=route+'-success'
            before=next(x for x in prior['results'] if x['name']==name)
            after=next(x for x in results if x['name']==name)
            equal=before['exit']==0 and after['exit']==0 and before['output']==after['output']
            results.append(dict(name=name+'-byte-equality',exit=0 if equal else 1,output='success trace bytes identical' if equal else 'success trace differs'))
            print(name+'-byte-equality', 'PASS' if equal else 'FAIL')
    report=dict(ref=a.ref,production_sha256=digest,compile_command=command,results=results,passed=sum(x['exit']==0 for x in results),failed=sum(x['exit']!=0 for x in results),windows=False,gpu=False,game=False)
    (a.out/'results.json').write_text(json.dumps(report,indent=2));print('COUNTS',report['passed'],report['failed']);return bool(report['failed'])

if __name__=='__main__':raise SystemExit(main())
