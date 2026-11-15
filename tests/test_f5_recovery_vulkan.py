#!/usr/bin/env python3
"""Dispatch exact production R4 HLSL using FP16 textures on software Vulkan.

The injected failures establish boundary recovery, not the game's producer cause.
Use --shader-header to retain and reproduce the original shader's red result.
"""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--out', type=Path, required=True)
p.add_argument('--dxc', default='dxc')
p.add_argument('--shader-header', type=Path, default=root/'OptiScaler/dlssnr/amd/F5GuideCopy.h')
p.add_argument('--expect-red', action='store_true')
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
shader = a.shader_header.read_text().split('R"(', 1)[1].split(')";', 1)[0]
(a.out/'f5.hlsl').write_text(shader)
steps = []
def run(name, command):
    env = dict(os.environ)
    env['VK_ICD_FILENAMES'] = '/usr/lib/chromium/vk_swiftshader_icd.json'
    r = subprocess.run(list(map(str,command)), capture_output=True, text=True, env=env)
    (a.out/(name+'.log')).write_text(r.stdout+r.stderr)
    steps.append(dict(name=name,command=list(map(str,command)),exit=r.returncode,environment={'VK_ICD_FILENAMES':env['VK_ICD_FILENAMES']}))
    print(name,r.returncode,r.stdout+r.stderr,flush=True)
    return r.returncode
ok = run('compile',[a.dxc,'-spirv','-fspv-use-unknown-image-format','-T','cs_6_0','-E','main','-fvk-u-shift',6,0,'-fvk-b-shift',8,0,a.out/'f5.hlsl','-Fo',a.out/'f5.spv']) == 0
if ok: ok = run('build',['c++','-std=c++20','-O2','-I'+str(root/'external/vulkan/include'),root/'tests/f5_recovery_vulkan.cpp','-l:libvulkan.so.1','-o',a.out/'dispatch']) == 0
if ok:
    result=run('dispatch',[a.out/'dispatch',a.out/'f5.spv']+(['--red'] if a.expect_red else []))
    log=(a.out/'dispatch.log').read_text()
    ok = result==3 and 'invalid target was not reconstructed from actual four donors' in log if a.expect_red else result==0
(a.out/'results.json').write_text(json.dumps(dict(passed=ok,expected_red=a.expect_red,shader_sha256=hashlib.sha256(shader.encode()).hexdigest(),source_header_sha256=hashlib.sha256(a.shader_header.read_bytes()).hexdigest(),harness_sha256=hashlib.sha256((root/'tests/f5_recovery_vulkan.cpp').read_bytes()).hexdigest(),runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),steps=steps,software_vulkan=True,physical_gpu=False,d3d12=False,sdk=False,fault_injected=True,game_root_cause_proved=False),indent=2))
raise SystemExit(not ok)
