#!/usr/bin/env python3
"""Odaklı NR Windows C++ hedefini ve HLSL girişlerini yalnız derler.

Windows/D3D12 çalıştırması, Shader Model 5 sürücü doğrulaması ve gerçek GPU testi değildir.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess


def overlay_directory(path):
    children = []
    for child in sorted(path.iterdir()):
        if child.is_dir():
            node = overlay_directory(child)
            if node['contents']:
                children.append(node)
        elif child.suffix.lower() in {'.h', '.hpp', '.inl', '.inc'}:
            children.append({'type':'file', 'name':child.name, 'external-contents':str(child)})
    return {'type':'directory', 'name':str(path), 'contents':children}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tools-root', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    cross = args.tools_root.resolve() / 'windows-cross'
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    msvc = cross / 'msvc'
    includes = [msvc/'crt/include', msvc/'sdk/include/ucrt', msvc/'sdk/include/um',
                msvc/'sdk/include/shared', msvc/'sdk/include/winrt']
    overlay = out/'windows-case.json'
    overlay.write_text(json.dumps({'version':0, 'case-sensitive':False, 'use-external-names':False,
                                    'roots':[overlay_directory(p) for p in includes]}), encoding='utf-8')
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = str(cross/'usr/lib/x86_64-linux-gnu') + ':' + env.get('LD_LIBRARY_PATH','')
    command = [str(cross/'usr/lib/llvm-20/bin/clang'), '--driver-mode=cl', '--target=x86_64-pc-windows-msvc',
               '/nologo','/std:c++latest','/MD','/EHsc','/W3','/utf-8','/DWIN32_LEAN_AND_MEAN','/DNOMINMAX',
               '/DUNICODE','/D_UNICODE','/Zc:__cplusplus','/clang:-fms-compatibility-version=19.44',
               '/clang:-ivfsoverlay','/clang:'+str(overlay)]
    command += ['/imsvc'+str(p) for p in includes]
    command += ['/c','/Tp'+str(repo/'tests/foveation_gpu_compile.cpp'), '/Fo'+str(out/'foveation_gpu_compile.obj')]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    results = [{'name':'Windows C++ hedef derlemesi','exit':result.returncode,'output':result.stdout+result.stderr}]
    shader_text = (repo/'OptiScaler/dlssnr/amd/Foveation.h').read_text(encoding='utf-8')
    shader = re.search(r'inline constexpr char Shader\[\] = R"\((.*?)\)";',shader_text,re.S)
    if shader is None:
        raise SystemExit('Odaklı NR HLSL kaynağı bulunamadı.')
    path = out/'foveation.hlsl'
    path.write_text(shader.group(1),encoding='utf-8')
    for entry in ('WarpColour','WarpGuides','UnwarpResult'):
        command = [str(cross/'dxc/bin/dxc'),'-T','cs_6_0','-E',entry,str(path),'-Fo',str(out/(entry+'.dxil'))]
        result = subprocess.run(command, env=env, capture_output=True, text=True)
        results.append({'name':'HLSL '+entry+' (DXC cs_6_0)','exit':result.returncode,
                        'output':result.stdout+result.stderr})
    report = {'kind':'Yalnız çapraz derleme','real_gpu_test':False,
              'passed':all(r['exit']==0 for r in results),'results':results}
    text = json.dumps(report,ensure_ascii=False,indent=2)+'\n'
    (out/'report.json').write_text(text,encoding='utf-8')
    print(text)
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
