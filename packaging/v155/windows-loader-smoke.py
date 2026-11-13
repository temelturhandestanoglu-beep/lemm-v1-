#!/usr/bin/env python3
"""Real Windows loader/export smoke; deliberately no feature/GPU success claim."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def child(path, symbols):
    import ctypes
    with os.add_dll_directory(str(path.parent)):
        library = ctypes.WinDLL(str(path))
        for symbol in symbols:
            getattr(library, symbol)
    print(json.dumps(dict(loaded=True, symbols=symbols)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package', type=Path)
    p.add_argument('--out', type=Path)
    p.add_argument('--child', type=Path)
    p.add_argument('--symbols', default='[]')
    a = p.parse_args()
    if os.name != 'nt':
        raise RuntimeError('This smoke requires actual Windows')
    if a.child:
        child(a.child.resolve(), json.loads(a.symbols))
        return
    package = a.package.resolve()
    manifest = json.loads((package / 'installer/release-manifest.json').read_text())
    names = {
        'sl.interposer.dll': ['slInit', 'slGetFeatureFunction', 'slSetD3DDevice', 'slSetTagForFrame'],
        'sl.common.dll': ['slGetPluginFunction'],
        'sl.dlss_g.dll': ['slGetPluginFunction'],
        'sl.reflex.dll': ['slGetPluginFunction'],
        'sl.pcl.dll': ['slGetPluginFunction'],
        'nvngx_dlss.dll': ['NVSDK_NGX_D3D12_Init', 'NVSDK_NGX_D3D12_CreateFeature',
                           'NVSDK_NGX_D3D12_EvaluateFeature', 'NVSDK_NGX_D3D12_ReleaseFeature'],
        'nvngx_dlssg.dll': ['NVSDK_NGX_D3D12_Init', 'NVSDK_NGX_D3D12_CreateFeature',
                            'NVSDK_NGX_D3D12_EvaluateFeature', 'NVSDK_NGX_D3D12_ReleaseFeature'],
        'NvLowLatencyVk.dll': []}
    result = dict(source_revision=manifest['source_revision'], windows_executed=True,
                  gpu_executed=False, feature_initialized=False, passed=False, files=[])
    for row in manifest['runtime']:
        path = package / row['source']
        if not row['source'].startswith('bundled/') or path.name not in names:
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != row['sha256']:
            raise ValueError('Loader input identity mismatch')
        proc = subprocess.run([sys.executable, __file__, '--child', str(path),
            '--symbols', json.dumps(names[path.name])], capture_output=True, text=True, timeout=60)
        result['files'].append(dict(path=row['destination'], sha256=actual, passed=proc.returncode == 0,
                                   exit_code=proc.returncode, output=proc.stdout, error=proc.stderr))
    result['passed'] = len(result['files']) == 9 and all(r['passed'] for r in result['files'])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(result, indent=2) + '\n')
    if not result['passed']:
        raise RuntimeError('Windows dependency/export loading failed; see evidence')


if __name__ == '__main__':
    main()
