#!/usr/bin/env python3
"""Compile exact production Smooth HLSL and dispatch it on a software Vulkan device."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--dxc', default='dxc')
    parser.add_argument('--baseline-root', type=Path)
    parser.add_argument('--icd', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    if args.icd:
        env['VK_ICD_FILENAMES'] = str(args.icd.resolve())
        env.pop('VK_DRIVER_FILES', None)
    steps = []
    sources = {}
    snapshots = {}
    tools = {}
    compiler = shutil.which(args.dxc)
    if compiler:
        path = Path(compiler).resolve()
        tools[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    for filename in env.get('VK_ICD_FILENAMES', '').split(':'):
        path = Path(filename)
        if filename and path.is_file():
            tools[str(path.resolve())] = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest = json.loads(path.read_text())
            library = path.parent / manifest['ICD']['library_path']
            if library.is_file():
                tools[str(library.resolve())] = hashlib.sha256(library.read_bytes()).hexdigest()

    def run(name, command):
        command = list(map(str, command))
        result = subprocess.run(command, capture_output=True, text=True, env=env, timeout=120)
        output = result.stdout + result.stderr
        (out / (name + '.log')).write_text(output)
        steps.append(dict(name=name, command=command, exit=result.returncode, output=output))
        print(name, result.returncode, output.strip(), flush=True)
        return result.returncode == 0

    variants = [('current', root, 'bounded')]
    if args.baseline_root:
        variants.insert(0, ('baseline', args.baseline_root.resolve(), 'reproduces'))
    ok = True
    for name, source_root, expectation in variants:
        source_dir = source_root / 'OptiScaler/legacy_motion/motion'
        for filename in ('OpticalFlow_Hlsl.h', 'Luma_Hlsl.h', 'CameraFusion_Hlsl.h', 'CameraModel_Hlsl.h'):
            path = source_dir / filename
            original = path.read_bytes()
            snapshots[path] = original
            sources[str(path)] = hashlib.sha256(original).hexdigest()
        extractor = out / (name + '-extract.cpp')
        extractor.write_text('#include <iostream>\n#include "legacy_motion/motion/OpticalFlow_Hlsl.h"\n'
                             'int main(){std::cout << OpticalFlowHlsl::kSource;}\n')
        binary = out / (name + '-extract')
        built = run(name + '-extract-build', ['c++', '-std=c++20', '-O1', '-I' + str(source_root / 'OptiScaler'), extractor, '-o', binary])
        ok = built and ok
        if not built:
            continue
        extracted = subprocess.run([str(binary)], capture_output=True, check=True)
        hlsl = out / (name + '.hlsl')
        hlsl.write_bytes(extracted.stdout)
        sources[name + ':expanded-kSource'] = hashlib.sha256(extracted.stdout).hexdigest()
        common = [args.dxc, '-T', 'cs_6_0', '-E', 'Smooth', '-O3', hlsl]
        ok = run(name + '-dxil', common + ['-Fo', out / (name + '.dxil'), '-Fc', out / (name + '-dxil.txt')]) and ok
        ok = run(name + '-spirv', common + ['-spirv', '-fspv-use-unknown-image-format', '-fvk-use-dx-layout',
                 '-fvk-u-shift', 8, 0, '-fvk-b-shift', 10, 0, '-fvk-s-shift', 11, 0,
                 '-Fo', out / (name + '.spv'), '-Fc', out / (name + '-spirv.txt')]) and ok
    ok = run('harness-build', ['c++', '-std=c++20', '-O2', '-I' + str(root / 'external/vulkan/include'),
             root / 'tests/smooth_region163_vulkan.cpp', '-l:libvulkan.so.1', '-o', out / 'dispatch']) and ok
    if ok:
        for name, _, expectation in variants:
            ok = run(name + '-dispatch', [out / 'dispatch', out / (name + '.spv'), expectation]) and ok
    unchanged = all(path.read_bytes() == original for path, original in snapshots.items())
    dispatches = [step for step in steps if step['name'].endswith('-dispatch')]
    software = bool(dispatches) and all(step['exit'] == 0 and 'software_vulkan=true' in step['output'] for step in dispatches)
    report = dict(passed=ok and unchanged, source_unchanged=unchanged, source_sha256=sources, steps=steps,
                  tool_sha256=tools, dispatch_attempted=bool(dispatches),
                  vk_icd_filenames=env.get('VK_ICD_FILENAMES'),
                  scope='Unmodified expanded production kSource; real Smooth 16x16 group dispatch; RGBA16F image load/store, R32 luma/depth, real sampling and group barriers on software Vulkan.',
                  software_vulkan=software, physical_gpu=False, windows=False, d3d12=False, game=False,
                  upstream_match=False, fps_measured=False)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
