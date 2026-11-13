#!/usr/bin/env python3
"""Execute real FSR3.0 input context/dispatch/configuration and DX12 buffer/swapchain adapters."""
import argparse, hashlib, json, subprocess, os, re
from pathlib import Path
from test_custom_fg_runtime import block


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
 source=(root/'OptiScaler/inputs/FG/FSR3_Dx12_FG.cpp').read_text()
 sections={k:block(source,v) for k,v in [('BUFFER','static bool CreateBufferResource('),('RELEASE','static void ReleaseBuffers()'),('RESET','static void ResetInterpolationInput()'),('CURRENT','static bool IsCurrentInterpolationContext('),('OWNER','static bool OwnsCurrentInterpolationContext('),('SAME','static bool IsCurrentInterpolationSwapchain('),('CREATE','hkffxFrameInterpolationContextCreate('),('DISPATCH','static Fsr3::FfxErrorCode hkffxFrameInterpolationDispatch('),('DESTROY','static Fsr3::FfxErrorCode hkffxFrameInterpolationContextDestroy('),('CONFIGURE','static Fsr3::FfxErrorCode hkffxFsr3ConfigureFrameGeneration('),('CONFIGURESC','static Fsr3::FfxErrorCode hkffxSetFrameGenerationConfigToSwapchainDX12('),('SWAPCHAIN','static Fsr3::FfxErrorCode hkffxCreateFrameinterpolationSwapchainDX12('),('HWND','static Fsr3::FfxErrorCode hkffxCreateFrameinterpolationSwapchainForHwndDX12(')]}
 # Start at the function definition rather than typedef/callsite; the signature's split line is retained.
 sections['CREATE']='static Fsr3::FfxErrorCode\n'+sections['CREATE']
 sections['QUEUE']=block((root/'OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp').read_text(),'void DLSSG_Dx12::SetCommandQueue(')
 public=(root/'OptiScaler/include/fsr3/ffx_fsr3.h').read_text();interp=(root/'OptiScaler/include/fsr3/ffx_frameinterpolation.h').read_text()
 sections['PUBLIC']='\n'.join([re.search(r'^#define FFX_SDK_DEFAULT_CONTEXT_SIZE.*$',(root/'OptiScaler/include/fsr3/ffx_types.h').read_text(),re.M)[0], re.search(r'^#define FFX_FSR3UPSCALER_CONTEXT_SIZE.*$',(root/'OptiScaler/include/fsr3/ffx_fsr3upscaler.h').read_text(),re.M)[0],re.search(r'^#define FFX_OPTICALFLOW_CONTEXT_SIZE.*$',(root/'OptiScaler/include/fsr3/ffx_opticalflow.h').read_text(),re.M)[0],re.search(r'^#define FFX_FRAMEINTERPOLATION_CONTEXT_SIZE.*$',interp,re.M)[0],block(public,'typedef struct FfxFsr3Context\n')+' FfxFsr3Context;',block(interp,'typedef struct FfxFrameInterpolationContext\n')+' FfxFrameInterpolationContext;'])
 fixture=Path(__file__).with_name('fsr30_anr_adapter.cpp.in').read_text()
 for k,v in sections.items():fixture=fixture.replace('// @'+k+'@',v)
 unit=out/'fsr30.cpp';unit.write_text(fixture);binary=out/'fsr30'
 cmd=['c++','-std=c++20','-g','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all',str(unit),'-o',str(binary)]
 r=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr)
 if r.returncode:print(r.stderr);return r.returncode
 records=[]
 for case in ['create-dispatch-reset-resize','repeated-create-destroy','configure-state','destroy-clears-callbacks','destroy-clears-borrowed-ui','destroy-invalidates-context','buffer-resize-failure-recovery','queue-change','invalid-arguments','recreate-clears-callbacks','overlap-destroy','overlap-dispatch','overlap-configure','overlap-swapchain-configure','overlap-swapchain-interface-alias']:
  r=subprocess.run([str(binary),case],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'});records.append({'case':case,'exit_code':r.returncode,'output':r.stdout+r.stderr});print(case,r.returncode,(r.stdout+r.stderr).strip())
 (out/'results.json').write_text(json.dumps({'cases':records,'production_source_sha256':hashlib.sha256(source.encode()).hexdigest(),'production_sections_sha256':{k:hashlib.sha256(v.encode()).hexdigest()for k,v in sections.items()},'compile_command':cmd,'windows_executed':False,'gpu_executed':False,'modeled_boundaries':['COM device/resource/factory','FG resource and context sink (DLSSG output)','provider callbacks','DeferredRelease retirement']},indent=2)+'\n')
 return int(any(x['exit_code']for x in records))
if __name__=='__main__':raise SystemExit(main())
