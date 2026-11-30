#!/usr/bin/env python3
"""Reproduce NR colour CPU, actual shader, and software Vulkan evidence.

Example: python tools/test-nr-colour-guard.py --dxc /path/dxc --icd /path/vk_swiftshader_icd.json --out /path/evidence
No game/model input is needed or read. Requires a C++20 compiler, Vulkan loader,
and a software Vulkan ICD supporting storage images without a fixed format.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--dxc',type=Path,required=True)
p.add_argument('--icd',type=Path,required=True)
p.add_argument('--cxx',default='c++')
p.add_argument('--baseline-chroma-zero',type=Path,help='Prior baseline actual-shader C4 zero-setting readback; require byte equality')
p.add_argument('--out',type=Path,required=True)
a=p.parse_args();root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',VK_ICD_FILENAMES=str(a.icd.resolve()))
report={'passed':False,'software_vulkan_executed':False,'gpu_hardware_executed':False,'windows_executed':False,'test_cases':[],'commands':[]}
def run(name,command):
    result=subprocess.run([str(v) for v in command],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (out/(name+'.log')).write_text(result.stdout)
    report['commands'].append({'name':name,'command':[str(v) for v in command],'exit_code':result.returncode})
    if result.returncode:raise RuntimeError(name+' failed; see '+str(out/(name+'.log')))
    return result.stdout
try:
    run('shader-closure',[sys.executable,root/'tools/build-nr-colour-guard-shader.py','--dxc',a.dxc.resolve(),'--out',out/'dxil','--check'])
    for name in ('nr_colour_guard_tests','nr_colour_palette_tests','nr_resource_lifetime','nr_chroma_fidelity114'):
        run('compile-'+name,[a.cxx,'-std=c++20','-O2',root/'tests'/ (name+'.cpp'),'-o',out/name])
        run(name,[out/name]);report['test_cases'].append(name)
    spirv=out/'spirv';spirv.mkdir(exist_ok=True)
    for entry in ('Tiles','Reduce','Apply'):
        run('spirv-'+entry,[a.dxc.resolve(),'-spirv','-T','cs_6_0','-E',entry,'-O3','-HV','2016','-Ges','-WX','-fspv-target-env=vulkan1.1','-fspv-use-unknown-image-format','-fvk-t-shift','0','0','-fvk-u-shift','2','0','-fvk-b-shift','5','0',root/'OptiScaler/dlssnr/amd/NrColourGuard.hlsl','-Fo',spirv/(entry+'.spv')])
    run('compile-vulkan',[a.cxx,'-std=c++20','-O2','-I'+str(root/'external/vulkan/include'),root/'tests/nr_colour_guard_vulkan.cpp','-Wl,-l:libvulkan.so.1','-o',out/'vulkan-test'])
    log=run('software-vulkan',[out/'vulkan-test',spirv,'--all',out/'chroma-zero.bin']);report['software_vulkan_executed']=True
    if a.baseline_chroma_zero:
        baseline=a.baseline_chroma_zero.resolve();actual=out/'chroma-zero.bin'
        report['chroma_zero_baseline']={'path':str(baseline),'sha256':hashlib.sha256(baseline.read_bytes()).hexdigest(),'actual_sha256':hashlib.sha256(actual.read_bytes()).hexdigest(),'bytes':actual.stat().st_size,'equal':baseline.read_bytes()==actual.read_bytes()}
        if not report['chroma_zero_baseline']['equal']:raise RuntimeError('C4 zero-setting actual shader output differs from baseline bytes')
        report['test_cases'].append('C4 zero-setting actual shader output byte-identical to baseline')
    report['test_cases']+=['actual paired RGB / fixed nonlinear grade','dominant sky/ground repeated minorities','1001 immutable-reference pan frames','automatic continuous-pan initialization','black/loading/single-colour rejection','automatic menu/world recovery and return','30/60Hz and irregular transient acquisition; 240-to-30Hz burst', 'time-trajectory sampling agreement and explicit manual tone', 'SDR-HDR-SDR CPU epoch and shader reacquisition','source illumination/exposure and coloured light','within-bin variance counterexample','epoch recreation and optional recapture','admission-zero unchanged image and state','RGBA16F exhaustive 8/10-bit roundtrip']
    report['test_cases']+=['manual lock never learns without explicit capture','manual lock survives long incompatible scene and rejects invalid recapture','manual 2-stop correction versus 0.25-stop cap','manual recapture and model/context epoch invalidation']
    report['test_cases']+=['C4 zero-setting repeat bit equality','C4 full source chromaticity and corrected NR luminance','C4 half-fidelity linear midpoint','C4 gamut-bound luminance preservation','C4 black source exact bypass','C4 black NR exact bypass','C4 admission-zero exact image and state bypass']
    dx12=(root/'OptiScaler/dlssnr/amd/NrColourGuardDx12.h').read_text()
    constants=re.search(r'struct Constants\s*\{[^}]+\};',dx12)
    if not constants:raise RuntimeError('Production colour Constants declaration missing')
    unit=out/'chroma-constants.cpp';unit.write_text('#include <cstddef>\nusing UINT=unsigned;\n'+constants.group()+'\nstatic_assert(sizeof(Constants)==36);\nstatic_assert(offsetof(Constants,chromaFidelity)==32);\nint main(){}\n')
    run('compile-chroma-constants',[a.cxx,'-std=c++20',unit,'-o',out/'chroma-constants'])
    run('chroma-constants',[out/'chroma-constants'])
    if not re.search(r'params\[1\]\.Constants\s*=\s*\{\s*0\s*,\s*0\s*,\s*9\s*\}',dx12) or not re.search(r'SetComputeRoot32BitConstants\(\s*1\s*,\s*9\s*,\s*&constants\s*,\s*0\s*\)',dx12):raise RuntimeError('Production colour root constants are not nine values')
    hlsl=(root/'OptiScaler/dlssnr/amd/NrColourGuard.hlsl').read_text()
    if not re.search(r'if\s*\(\s*chromaFidelity\s*>\s*0\.f\s*\)\s*result\s*=\s*NcgChromaFidelity',hlsl):raise RuntimeError('C4 shader fidelity branch lacks the zero-disabled guard')
    report['test_cases'].append('C4 production constant layout 36 bytes, fidelity offset 32, nine root constants, disabled shader branch')
    report['metrics']={key:float(value) for key,value in re.findall(r'(chroma114_cases|chroma114_frames|chroma114_luma_error|chroma114_chroma_error|chroma114_midpoint_error|frames|worst_luma_error|worst_reference_chroma_stops|wall_ms_including_upload_wait_readback|half_storage_frames|half_luma_error|half_reference_chroma_stops|transient_cases|worst_settled_cast_error)=([0-9.eE+-]+)',log)}
    report['scope']='CPU contracts and actual compiled HLSL on explicit software Vulkan ICD; timings include uploads, synchronous test waits and readbacks. No Windows/game/hardware execution.'
    report['icd']={'path':str(a.icd.resolve()),'sha256':hashlib.sha256(a.icd.read_bytes()).hexdigest()}
    report['passed']=True
except Exception as error:
    report['error']=str(error)
finally:
    report['source_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    files=list((root/'OptiScaler/dlssnr/amd').glob('NrColourGuard*'))
    files += [root/'tests'/name for name in ['nr_chroma_fidelity114.cpp','nr_colour_guard_vulkan.cpp','nr_colour_guard_tests.cpp','nr_colour_palette_tests.cpp','frame_admission_140_present.h','present_source_detail.cpp.in']]
    files += [root/x for x in ['OptiScaler/dlssnr/amd/PresentExperimental.h','OptiScaler/Config.h','OptiScaler/Config.cpp','OptiScaler/dlssnr/DlssNr_Menu.cpp','OptiScaler/dlssnr/backend/LmxxfBackend.cpp','OptiScaler/dlssnr/backend/LmxxfBackend.h','OptiScaler/dlssnr/backend/MochizukiAppearanceKeys.inc','OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp','OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h','OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h','OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiColourActivity.h','OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiInfoBytes.h','OptiScaler/OptiScaler.vcxproj','packaging/h025/rebuild/build-optiscaler-cross.py','tools/build-nr-colour-guard-shader.py','tools/test-nr-colour-guard.py']]
    report['source_sha256']={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('commands','source_sha256')},indent=2))
sys.exit(0 if report['passed'] else 1)
