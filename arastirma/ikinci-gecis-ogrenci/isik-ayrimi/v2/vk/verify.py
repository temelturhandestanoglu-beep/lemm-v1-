"""CPU vs SwiftShader, development inputs only. No network data needed.

source v2/env.sh
OPENBLAS_NUM_THREADS=1 taskset -c 8 python -B v2/vk/verify.py >v2/vk/parity.csv

TOOL defaults to /tmp/vktools. GLSLC, CXX, VULKAN_INCLUDE, SWIFTSHADER_ICD
override individual tools. Shader buffers are contiguous 32-bit [plane,T,H,W].
"""
import csv
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from gate import track
from holdout import KEYS, scene
from inputs import vector
from motion import robust

HERE = Path(__file__).resolve().parent
TOOL = Path(os.environ.get('TOOL', '/tmp/vktools'))
SHAPE = (10, 256, 256)


def median_code():
    """Batcher odd-even merge network. Pad 25 to 32 with +inf, prune to rank 12."""
    pairs = []
    def merge(lo, length, step):
        twice = 2 * step
        if twice < length:
            merge(lo, length, twice)
            merge(lo + step, length, twice)
            for i in range(lo + step, lo + length - step, twice):
                pairs.append((i, i + step))
        else:
            pairs.append((lo, lo + step))

    def sort(lo, length):
        if length > 1:
            sort(lo, length // 2)
            sort(lo + length // 2, length // 2)
            merge(lo, length, 1)

    sort(0, 32)
    needed = {12}
    code = []
    for a,b in reversed(pairs):
        if b < 25 and (a in needed or b in needed):
            needed.update((a,b))
            code.append(f'{{ vec2 u=v[{a}], w=v[{b}]; v[{a}]=min(u,w); v[{b}]=max(u,w); }}')
    return '\n'.join(reversed(code)) + '\n'


@contextmanager
def device(shader, layout, stages):
    """Reusable harness for 8x8 kernels and (stage, first frame, count) triples.
    layout is (input planes, UINT_MAX scratch, zero scratch, output planes).
    """
    icd = os.environ.get('SWIFTSHADER_ICD', os.environ.get('VK_ICD_FILENAMES',
                                                        str(TOOL/'vk_swiftshader_icd.json')))
    env = dict(os.environ, VK_ICD_FILENAMES=icd, VK_DRIVER_FILES=icd)
    with TemporaryDirectory(dir=HERE) as directory:
        tmp = Path(directory)
        exe, spv = tmp / 'run', tmp / 'replay.spv'
        (tmp/'median.glsl').write_text(median_code())
        sp.run([os.environ.get('GLSLC', TOOL/'glslc'), '--target-env=vulkan1.2',
                '-I'+str(tmp), '-O', shader, '-o', spv], check=True)
        sp.run([os.environ.get('CXX', 'g++'), '-std=c++17', '-O2',
                '-I'+os.environ.get('VULKAN_INCLUDE', str(TOOL/'include')),
                HERE/'replay.cpp', '-o', exe, '-l:libvulkan.so.1'], check=True)
        cmd = [exe, spv, *map(str,layout), *[f'{s}:{t}:{n}' for s,t,n in stages]]
        with sp.Popen(cmd, env=env, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
            def run(*arrays):
                assert sum(x.shape[3] for x in arrays) == layout[0]
                for x in arrays:
                    assert x.shape[:3] == SHAPE and x.dtype.itemsize == 4
                    for plane in x.transpose(3,0,1,2):
                        proc.stdin.write(np.ascontiguousarray(plane))
                proc.stdin.flush()
                result = np.empty((layout[-1], *SHAPE), 'u4')
                if proc.stdout.readinto(result) != result.nbytes:
                    raise RuntimeError('incomplete Vulkan output')
                return result
            yield run
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError(f'Vulkan replay exited with {proc.returncode}')


def main():
    cv2.setNumThreads(1)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['scene','motion','field','scalars','different','max_abs'])
    stages = [(0,0,10), (1,1,9)] + [(2,t,1) for t in range(1,10)]
    failures = 0
    with device(HERE/'motion.comp', (5,3,0,4), stages) as run:
        for k in KEYS:
            c = scene(k)
            for mode in ('exact','noise','half'):
                mv = vector(c,k,mode)
                hit, filtered = robust(c['x'],mv)
                age = track(hit,filtered)
                data = run(c['x'],mv)
                actual = data[:2].view('f').transpose(1,2,3,0)
                for field,cpu,vk in (('filtered',filtered,actual),('hit',hit,data[2]),('age',age,data[3])):
                    err = np.abs(cpu.astype('f')-vk.astype('f'))
                    count = np.count_nonzero(cpu != vk)
                    failures += count
                    writer.writerow([k,mode,field,cpu.size,count,float(err.max())])
                sys.stdout.flush()
    if failures:
        raise SystemExit(f'{failures} different scalar results (zero tolerance)')


if __name__ == '__main__':
    main()
