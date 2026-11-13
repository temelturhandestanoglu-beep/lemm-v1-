#!/usr/bin/env python3
"""Run actual RenoDX Interleaved scheduling/facts on software Vulkan.

Repeated --shaders directories overlay in order. Only copied test SPIR-V storage
types change for SwiftShader; production files and shader arithmetic stay intact.
The network writes a constant answer: no physical GPU, model or FPS evidence.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--shaders', type=Path, action='append', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--icd', default=os.environ.get('LEMMYLEVNI_TEST_VK_ICD',
                                               '/usr/lib/chromium/vk_swiftshader_icd.json'))
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    files = [ROOT/'third_party/mochizuki/windows/src/core/nr_renodx.cpp',
             ROOT/'third_party/mochizuki/windows/src/core/nr_renodx.hpp',
             ROOT/'tests/renodx_interleaved_149.cpp',
             ROOT/'tests/renodx_sdr_copy_140_typed.py']

    def report(passed=False):
        (out/'results.json').write_text(json.dumps(dict(
            passed=passed, commands=rows, icd=a.icd,
            scope='Actual Stage with constant network and copied typed shaders; no game, physical GPU, model or FPS evidence'), indent=2)+'\n')

    def run(name, command, env=None):
        command = list(map(str, command))
        cp = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
        (out/(name+'.log')).write_text(cp.stdout+cp.stderr)
        rows.append(dict(name=name, command=command, exit_code=cp.returncode))
        report()
        print(name, cp.returncode, flush=True)
        if cp.returncode:
            raise SystemExit(cp.stdout+cp.stderr or cp.returncode)

    for i, source in enumerate(a.shaders):
        source = source.resolve()
        if not source.is_dir():
            p.error('shader directory does not exist: '+str(source))
        files.extend(sorted(source.glob('*.spv')))
        run('typed-'+str(i), [sys.executable, ROOT/'tests/renodx_sdr_copy_140_typed.py', source, out/'typed'])
    for name in ('legacy_encode', 'legacy_reduce', 'il', 'il0', 'il_mv', 'il_pp'):
        if not (out/'typed/rgba8'/('renodx_'+name+'.spv')).is_file():
            p.error('shader overlays are incomplete: renodx_'+name+'.spv')
    before = {str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    (out/'source-hashes.json').write_text(json.dumps(before, indent=2)+'\n')
    run('compile', [os.environ.get('CXX', 'g++'), '-std=c++20', '-O2',
        '-Iexternal/vulkan/include', '-Ithird_party/mochizuki/windows/src/core',
        ROOT/'third_party/mochizuki/windows/src/core/nr_renodx.cpp',
        ROOT/'tests/renodx_interleaved_149.cpp', '-Wl,-l:libvulkan.so.1', '-o', out/'stage'])
    run('stage', [out/'stage', out/'typed'], dict(os.environ, VK_ICD_FILENAMES=a.icd))
    if any(hashlib.sha256(Path(f).read_bytes()).hexdigest()!=digest for f, digest in before.items()):
        raise SystemExit('Production source/shaders changed during the test')
    report(True)


if __name__ == '__main__':
    main()
