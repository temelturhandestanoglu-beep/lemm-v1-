#!/usr/bin/env python3
"""Replay actual bridge copy + Context completion + Blit CPU lifetime sections, mocked D3D boundary."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from test_present_guide_safety import block
root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--mutations',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
context=(root/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
bridge=(root/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
blit=(root/'OptiScaler/with_dx12/LegacyUpscaleBlit.h').read_text()
sections={'COPY':block(bridge,'bool Dx11wDx12SC::_CopyDx11SharedToDx12FGBackBuffer('),
 'WAIT':block(context,'    bool WaitForFrame('),'POST_WAIT':block(context,'    bool WaitForPost('),
 'BORROW_WAIT':block(context,'    bool WaitForBorrowedCanvas(') if '    bool WaitForBorrowedCanvas(' in context else 'bool WaitForBorrowedCanvas(DWORD&){return true;}',
 'ADMISSION':block(context,'inline bool CanvasReadyForWrite(') if 'inline bool CanvasReadyForWrite(' in context else 'inline bool CanvasReadyForWrite(ID3D12Resource*,DWORD&){return true;}',
 'ENSURE':blit[blit.index('    bool Ensure('):blit.index('        D3D12_HEAP_PROPERTIES heap {};')],
 'RECORD':block(blit,'    void Record('),'BARRIER':block(blit,'    static void Barrier('),
 'CAPTURE':context[context.index('        CaptureBorrowedCanvas(upscaleLayout?'):context.index(';',context.index('        CaptureBorrowedCanvas(upscaleLayout?'))+1],
 'BORROW':block(context,'    void CaptureBorrowedCanvas(')}
unit=Path(__file__).with_name('canvas_lifetime162.cpp.in').read_text()
for k,v in sections.items():unit=unit.replace('// @'+k+'@',v)
cpp=a.out/'canvas.cpp';cpp.write_text(unit);exe=a.out/'canvas'
build=subprocess.run(['c++', '-include', str(root/'tests/present_progress_fixture.h'),'-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(root/'OptiScaler'),str(cpp),'-o',str(exe)],capture_output=True,text=True)
(a.out/'compile.log').write_text(build.stdout+build.stderr)
if build.returncode:print(build.stderr);raise SystemExit(1)
results=[]
for case in ['ready-native-neural','ready-native-guides','ready-full-neural','ready-full-guides','post-busy','post-within-budget','main-busy','main-within-budget','main-signal-failed','post-signal-failed','post-removed','main-removed','false-wake','old-main-proof','old-context-owner','outside-context-vector','unrelated-context','shared-budget','partial-budget','two-owners-budget','rebuild-copy-busy','rebuild-copy-ready-soon','rebuild-owner-busy','layout-switch-busy','layout-switch-ready']:
 r=subprocess.run([str(exe),case],capture_output=True,text=True,env={**__import__('os').environ,'ASAN_OPTIONS':'detect_leaks=0'})
 results.append(dict(case=case,exit=r.returncode,output=r.stdout+r.stderr));print(case,r.returncode,(r.stdout+r.stderr).strip())
if a.mutations:
 mutations=[
  ('omit-reader-gate','bool canvasReady = AmdPresentExperimental::CanvasReadyForWrite(_upscale->Canvas(), canvasBudget);','bool canvasReady = true;','post-busy'),
  ('current-context-only','for(auto* owner:canvasOwners)','for(auto* owner:std::vector<Context*>{context})','outside-context-vector'),
  ('omit-copy-proof','if (canvasReady && GpuFence::Read(_copyFence, _lastInteropCopyFenceValue)', 'if (false && GpuFence::Read(_copyFence, _lastInteropCopyFenceValue)','rebuild-copy-busy'),
  ('reuse-budget','const DWORD grant=budget;budget=0;','const DWORD grant=budget;','two-owners-budget'),
  ('omit-main-proof','!owner->WaitForBorrowedCanvas(budget)','!owner->WaitForPost(0)','main-signal-failed'),
 ]
 for name,old,new,case in mutations:
  assert old in unit,name
  changed=a.out/(name+'.cpp');changed.write_text(unit.replace(old,new));binary=a.out/name
  build=subprocess.run(['c++', '-include', str(root/'tests/present_progress_fixture.h'),'-std=c++20','-O1','-I'+str(root/'OptiScaler'),str(changed),'-o',str(binary)],capture_output=True,text=True)
  run=subprocess.run([str(binary),case],capture_output=True,text=True) if build.returncode==0 else None
  rejected=run is not None and run.returncode==1 and ('caller admitted unsafe Canvas' in run.stderr or 'budget exceeded' in run.stderr)
  results.append(dict(case='mutation:'+name,exit=0 if rejected else 1,build=build.returncode,output=run.stdout+run.stderr if run else build.stderr))
  print(name,'REJECTED' if rejected else 'MISSED')
(a.out/'results.json').write_text(json.dumps(dict(passed=all(r['exit']==0 for r in results),cases=results,sections=sections,source_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in [('context',context),('bridge',bridge),('blit',blit)]},gpu=False,sdk=False),indent=2));raise SystemExit(any(r['exit'] for r in results))
