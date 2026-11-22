#!/usr/bin/env python3
"""Dispatch unmodified expanded C4 and current Match on software Vulkan, comparing every output byte."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
C4 = '807ce85b27617bb8f5e6403125fca0d16b5a61781d726400e915e50670456d67'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-root', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--dxc', default='dxc')
    parser.add_argument('--icd', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    extractor = out / 'expand.cpp'
    extractor.write_text('#include <iostream>\n#include "legacy_motion/motion/OpticalFlow_Hlsl.h"\n'
                         'int main(){std::cout << OpticalFlowHlsl::kSource;}\n')
    shaders = []
    for variant, root in [('c4', args.baseline_root), ('current', ROOT)]:
        binary = out / ('expand-' + variant)
        subprocess.run(['c++', '-std=c++20', '-I'+str(root / 'OptiScaler'), extractor, '-o', binary], check=True)
        source = subprocess.check_output([binary])
        digest = hashlib.sha256(source).hexdigest()
        if variant == 'c4' and digest != C4:
            raise ValueError('expanded baseline differs from ed15861')
        hlsl = out / (variant + '.hlsl')
        hlsl.write_bytes(source)
        spv = out / (variant + '.spv')
        subprocess.run([args.dxc, '-T', 'cs_6_0', '-E', 'Match', '-O3', '-spirv',
                        '-fspv-use-unknown-image-format', '-fvk-use-dx-layout', '-fvk-u-shift', '8', '0',
                        '-fvk-b-shift', '10', '0', '-fvk-s-shift', '11', '0', hlsl, '-Fo', spv], check=True)
        print(variant, 'expanded_sha256=' + digest, 'spirv_sha256=' + hashlib.sha256(spv.read_bytes()).hexdigest(), flush=True)
        shaders.append(spv)
    runner = out / 'dispatch'
    subprocess.run(['c++', '-std=c++20', '-O2', '-I'+str(ROOT / 'external/vulkan/include'),
                    ROOT/'tests/f5_cost25_vulkan.cpp', '-l:libvulkan.so.1', '-o', runner], check=True)
    env = dict(os.environ)
    if args.icd:
        env['VK_ICD_FILENAMES'] = str(args.icd.resolve())
        env.pop('VK_DRIVER_FILES', None)
    result = subprocess.run([runner, *shaders], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    print(result.stdout, end='')
    (out / 'dispatch.log').write_text(result.stdout)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
