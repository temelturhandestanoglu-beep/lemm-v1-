#!/usr/bin/env python3
"""Run actual wrapper admission/pacing bodies with controlled thread and native boundaries."""
from pathlib import Path
import argparse,subprocess,json,hashlib,sys,os
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.source=a.source.resolve();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(a.source/'tests'))
from test_com_init104 import function
root=Path(__file__).resolve().parent
fixture=(root/'xefg_present_admission104.cpp.in').read_text();manifest=[]
swap='OptiScaler/wrapped/wrapped_swapchain.cpp';life='OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h'
items={
 'CTOR':(swap,'WrappedIDXGISwapChain4::WrappedIDXGISwapChain4('),'DTOR':(swap,'WrappedIDXGISwapChain4::~WrappedIDXGISwapChain4()'),
 'QI':(swap,'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::QueryInterface('),'ADDREF':(swap,'ULONG STDMETHODCALLTYPE WrappedIDXGISwapChain4::AddRef('),
 'PRESENT':(swap,'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::Present('),'PRESENTIMPL':(swap,'HRESULT WrappedIDXGISwapChain4::PresentImpl('),
 'PRESENT1':(swap,'HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::Present1('),'PRESENT1IMPL':(swap,'HRESULT WrappedIDXGISwapChain4::Present1Impl('),
 'IDENTITY':(life,'inline std::uintptr_t Identity('),'REGISTER':(life,'inline bool RegisterOwner('),'OWNEROF':(life,'inline std::optional<OwnerSnapshot> OwnerOf('),
 'SCOPES':(life,'namespace OwnerScopes'),'FORWARD':(life,'class NativeForwardScope'),'RESIZEFORWARD':(life,'class ResizeForwardScope'),
 'PRESENTSCOPE':(life,'class PresentScope'),'MAINTENANCE':(life,'class MaintenanceScope'),
 'PACING':('OptiScaler/menu/menu_overlay_dx.cpp','void MenuOverlayDx::SpaceFrameGenerationPresent('),
}
for marker,(path,sig) in items.items():
 text=(a.source/path).read_text();body=function(text,sig)
 manifest.append({'path':path,'signature':sig,'line':text[:text.index(sig)].count('\n')+1,'sha256':hashlib.sha256(body.encode()).hexdigest()})
 fixture=fixture.replace('@'+marker+'@',body+(';' if sig.startswith('class ') else ''))
(a.out/'actual.cpp').write_text(fixture)
(a.out/'SysUtils.h').write_text('#pragma once\n')
(a.out/'OwnedMutex.h').write_bytes((a.source/'OptiScaler/OwnedMutex.h').read_bytes())
cmd=['g++','-std=c++20','-O1','-g','-pthread','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-Wl,--wrap=pthread_rwlock_wrlock','-I'+str(a.out),'-I'+str(a.source),str(a.out/'actual.cpp'),'-o',str(a.out/'actual')]
r=subprocess.run(cmd,capture_output=True,text=True);(a.out/'compile.log').write_text(r.stdout+r.stderr)
results=[]
if r.returncode:print(r.stderr)
else:
 for case in ['spacing-present','spacing-present1','blocking-present','blocking-present1','nonblocking-present','nonblocking-present1','spacing-retire-present','spacing-retire-present1','spacing-resize-present','spacing-resize-present1','same-thread-reentry','same-thread-reentry-present1','maintenance-continuation','maintenance-continuation-present1','outer-context-worker','unrelated-owner-thread']:
  run=subprocess.run([str(a.out/'actual'),case],capture_output=True,text=True,timeout=8)
  (a.out/(case+'.log')).write_text(run.stdout+run.stderr)
  entry={'case':case,'exit_code':run.returncode}
  if run.stdout.strip():
   try:entry.update(json.loads(run.stdout))
   except json.JSONDecodeError:entry['stdout']=run.stdout
  if run.stderr:entry['stderr']=run.stderr
  results.append(entry);print(json.dumps(entry))
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=a.source,text=True).strip()
for path in ['OptiScaler/framegen/lifecycle/FrameBundle.h','OptiScaler/OwnedMutex.h']:
 manifest.append({'path':path,'sha256':hashlib.sha256((a.source/path).read_bytes()).hexdigest(),'whole_file':True})
(a.out/'results.json').write_text(json.dumps({'source':str(a.source),'source_commit':head,'scope':'Unchanged production constructor/QI/identity/scopes/owner registry/Present bodies/pacing function with boundary COM/Win32/native Present doubles; no vendor binary run','compile_command':cmd,'compile_exit':r.returncode,'production':manifest,'cases':results},indent=2)+'\n')
raise SystemExit(r.returncode or int(any(case['exit_code'] for case in results)))
