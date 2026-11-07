#!/usr/bin/env python3
"""Translate the original Lemmylevni fast/guard kernels for a shared D3D12 stage.

This builds kernels, not a Daniel frame adapter. Input/output capture and colour
space integration must be verified separately before any runtime enables them.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--mochi', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--glslang', type=Path, required=True)
parser.add_argument('--spirv-cross', type=Path, required=True)
parser.add_argument('--dxc', type=Path, required=True)
args = parser.parse_args()
source = args.mochi.resolve() / 'windows/shaders/passes'
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=True)

variants = {
    'prep8': ('st_prep', ['NR_ST_DIRECT=1']),
    'prep16': ('st_prep', ['NR_ST_DIRECT=1', 'NR_ST_N16=1']),
    'apply8': ('st_apply', ['NR_ST_DIRECT=1']),
    'apply16': ('st_apply', ['NR_ST_DIRECT=1', 'NR_ST_N16=1']),
    'box': ('st_box', []),
    'guard8': ('st_guard', []),
    'guard16': ('st_guard', ['NR_ST_N16=1']),
}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

manifest = {'status': 'compiled primitives; not connected to Daniel',
            'input_contract': 'Encoded proxy P and first-pass answer N; preserve alpha. Do not bind raw HDR directly.',
            'calibration': 'Match coefficients come from the supplied Mochi implementation, not Daniel measurements.',
            'variants': []}
for name, (kernel, definitions) in variants.items():
    spv, hlsl, dxil = (out / (name + extension) for extension in ('.spv', '.hlsl', '.dxil'))
    subprocess.run([str(args.glslang.resolve()), '-V', '--target-env', 'vulkan1.2', '-S', 'comp',
                    '-I' + str(source / 'include'), *['-D' + value for value in definitions],
                    str(source / (kernel + '.comp')), '-o', str(spv)], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    subprocess.run([str(args.spirv_cross.resolve()), str(spv), '--hlsl', '--shader-model', '60',
                    '--output', str(hlsl)], check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    subprocess.run([str(args.dxc.resolve()), '-T', 'cs_6_0', '-E', 'main', '-O3',
                    '-Fo', str(dxil), str(hlsl)], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    manifest['variants'].append({'name': name, 'source': str(source / (kernel + '.comp')),
                                 'defines': definitions, 'source_sha256': sha(source / (kernel + '.comp')),
                                 'spv_sha256': sha(spv), 'hlsl_sha256': sha(hlsl), 'dxil_sha256': sha(dxil)})
    print('COMPILED', name, flush=True)
(out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
print('SHARED FAST PRIMITIVES OK', len(variants))
