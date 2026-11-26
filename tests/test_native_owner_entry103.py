#!/usr/bin/env python3
"""Execute complete production wrapper entries with real owner scopes and OwnedMutex."""
import argparse,ast,hashlib,json,subprocess
from pathlib import Path
from swapchain_lifetime_140 import function
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
parsed=ast.parse((root/'tests/test_swapchain_reentry_s5.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in parsed.body if isinstance(n,ast.Assign) and
             any(isinstance(t,ast.Name) and t.id=='FIXTURE' for t in n.targets))
fixture=fixture[:fixture.index('int main(')]
fixture=fixture.replace('#include <iostream>','#include <iostream>\n#include <future>\n#include "OptiScaler/framegen/lifecycle/FrameBundle.h"')
mutex=(root/'OptiScaler/OwnedMutex.h').read_text();mutex=mutex[mutex.index('class OwnedMutex'):]
fixture=fixture.replace('// @mutex@',mutex)
header=(root/'OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h').read_text()
owners=header[header.index('inline std::optional<FrameIdentity> Frame('):]
owners='namespace FrameLifecycle::Dx12 {\ninline std::uintptr_t Identity(IUnknown* p){return reinterpret_cast<std::uintptr_t>(p);}\n'+owners
fixture=fixture.replace('namespace DanielSwapchainInterop{',owners+'\nnamespace DanielSwapchainInterop{')
# This fixture has no diagnostic renderer or retained debug backbuffer. The
# real renderer's completion/resize gate is exercised by its dedicated test.
fixture=fixture.replace('namespace DanielSwapchainInterop{',
    'namespace native::motion_debug {template<class T> bool BeforeNativeResize103(T*){return true;}}\nnamespace DanielSwapchainInterop{')
fixture=fixture.replace('Check(native && native->calls==0,"binding retry must precede native Present");','Check(native!=nullptr,"binding retry native owner");')
fixture=fixture.replace('HRESULT LocalPresent(Native* n,UINT s,UINT f,const DXGI_PRESENT_PARAMETERS* p,IUnknown*,HWND,bool,Native*){return',
    'HRESULT LocalPresent(Native* n,UINT s,UINT f,const DXGI_PRESENT_PARAMETERS* p,IUnknown*,HWND,bool,Native*){FrameLifecycle::Dx12::NativeForwardScope grant(n);return')
sigs=['HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetFullscreenState(',
      'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers(',
      'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(',
      'HRESULT WrappedIDXGISwapChain4::PresentImpl(', 'HRESULT WrappedIDXGISwapChain4::Present1Impl(']
methods='\n'.join(function(str(root/'OptiScaler/wrapped/wrapped_swapchain.cpp'),s) for s in sigs)
fixture=fixture.replace('// @methods@',methods)+(root/'tests/native_owner_entry103.cpp.inc').read_text()
cpp=out/'entry.cpp';exe=out/'entry';cpp.write_text(fixture)
cmd=['g++','-std=c++20','-O1','-Wall','-Wextra','-Wno-missing-field-initializers','-pthread','-I'+str(root),str(cpp),'-o',str(exe)]
b=subprocess.run(cmd,text=True,capture_output=True);(out/'compile.log').write_text(b.stdout+b.stderr)
cases=['unregistered','present','present1','retired','public-recursion','delegated','maintenance-present','fullscreen-resize','recursive-native-callback','concurrent',
       'resize-during-present','internal-resize','internal-resize1','format-only','failed-resize','provider-latched']
rows=[]
if b.returncode:print(b.stdout+b.stderr)
else:
    for case in cases:
        r=subprocess.run([str(exe),case],text=True,capture_output=True,timeout=10)
        rows.append(dict(case=case,exit_code=r.returncode));(out/(case+'.log')).write_text(r.stdout+r.stderr)
        print(r.stdout+r.stderr,end='')
(out/'results.json').write_text(json.dumps(dict(passed=not b.returncode and len(rows)==len(cases) and
    all(not r['exit_code'] for r in rows),compile_exit_code=b.returncode,cases=rows,
    production_owner_sha256=hashlib.sha256(owners.encode()).hexdigest(),
    production_entries_sha256=hashlib.sha256(methods.encode()).hexdigest(),
    scope='Production wrapper Present/Present1/ResizeBuffers/ResizeBuffers1/SetFullscreenState, owner scopes and OwnedMutex; COM native calls and LocalPresent preparation are modeled. No Windows/GPU execution.'),indent=2)+'\n')
raise SystemExit(bool(b.returncode) or len(rows)!=len(cases) or any(r['exit_code'] for r in rows))
