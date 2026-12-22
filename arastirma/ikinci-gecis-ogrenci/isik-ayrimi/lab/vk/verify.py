"""Research parity check. From repo root, after generating scenes 40..47:
OPENBLAS_NUM_THREADS=1 taskset -c 8 python -B lab/vk/verify.py >lab/vk/parity.csv
Requires C++17, Vulkan loader and SDK headers, glslc and SwiftShader.
Set TOOL or GLSLC, VULKAN_INCLUDE and SWIFTSHADER_ICD to override paths.
"""
import csv
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB))
from gate import detect, track, candidates
from holdout import scene

TOOL = Path(os.environ.get('TOOL', '/tmp/vktools'))
SHAPE = (10, 256, 256)


def build(tmp):
    exe, spv = tmp / 'run', tmp / 'replay.spv'
    sp.run([os.environ.get('GLSLC', TOOL/'glslc'), '--target-env=vulkan1.2',
            HERE/'replay.comp', '-o', spv], check=True)
    sp.run([os.environ.get('CXX', 'g++'), '-std=c++17', '-O2',
            '-I' + os.environ.get('VULKAN_INCLUDE', str(TOOL/'include')),
            HERE/'replay.cpp', '-o', exe, '-l:libvulkan.so.1'], check=True)
    return [exe, spv]


def replay(proc, *inputs):
    for x in inputs:
        assert x.shape[:3] == SHAPE and x.dtype == np.float32
        for plane in x.transpose(3, 0, 1, 2):
            proc.stdin.write(np.ascontiguousarray(plane))
    proc.stdin.flush()
    result = np.empty((11, *SHAPE), 'u4')
    if proc.stdout.readinto(result) != result.nbytes:
        raise RuntimeError('missing Vulkan output')
    rgb = result[2:].view('f').transpose(1, 2, 3, 0)
    return [result[0], result[1], *np.split(rgb, 3, axis=-1)]


def compare(csv_out, source, phase, mode, name, cpu, vk):
    assert cpu.shape == vk.shape and np.isfinite(vk).all()
    diff = np.abs(cpu.astype('f') - vk.astype('f'))
    tol = int(name == 'Komsu')  # at most one adjacent nonnegative binary16 value
    if vk.dtype == np.float32:
        assert vk.min() >= 0 and vk.max() <= 1
        a, b = cpu.astype('f2'), vk.astype('f2')
        assert np.array_equal(vk, b.astype('f')) and np.array_equal(cpu, a.astype('f'))
        steps = np.abs(a.view('u2').astype('i') - b.view('u2').astype('i'))
    else:
        steps = diff
    failures = int(np.count_nonzero(steps > tol))
    csv_out.writerow([source, phase, mode, name, diff.size, np.count_nonzero(diff),
                      float(diff.max()), int(steps.max()), tol, failures])
    return failures


def verify(proc):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['source', 'phase', 'motion', 'field', 'scalars', 'different',
                     'max_abs', 'max_steps', 'allowed_steps', 'over_tolerance'])
    failures = 0
    for source in [f'{kind}{k}' for k in range(40,48) for kind in ('obj','empty','twin')]:
        c = scene(int(source[-2:]), twin=source.startswith('twin'), empty=source.startswith('empty'))
        x = c['x']
        delta = np.diff(c['path'], axis=0, prepend=c['path'][:1])
        exact = np.where(c['fg'][..., None], -delta[:,1,None,None],
                         -delta[:,0,None,None]).astype('f')
        with np.load(LAB/'cache'/f'{source}.npz') as z:
            frames = z['frames']
        assert frames.shape == (2, 3, *SHAPE, 3) and frames.dtype == np.float16
        for phase in (0, 1):
            sade, regional = frames[phase, 1:3].astype('f')
            for mode in (('exact', 'ties') if source in ('obj40','twin40') else ('exact',)):
                mv = exact.copy()
                if mode == 'ties':
                    # Synthetic nearest-even tie and out-of-bounds parity probe.
                    # The RGB and both display baselines stay unmodified.
                    mv[1:, ::4, :, 0] += .5
                    mv[1:, 1::4, :, 0] -= 1.5
                    mv[1:, :, ::4, 1] -= .5
                    mv[1:, :, 1::4, 1] += 1.5
                hit = detect(x, mv)
                age = track(hit, mv)
                expected = dict(hit=hit, age=age, **candidates(x, mv, sade, regional, age))
                actual = replay(proc, x, mv, sade, regional)
                names = ['hit', 'age', 'Kapili', 'Kisa', 'Komsu']
                for name, vk in zip(names, actual):
                    failures += compare(writer, source, phase, mode, name, expected[name], vk)
                del expected, actual, vk
    return failures


def main():
    icd = os.environ.get('SWIFTSHADER_ICD', str(TOOL/'vk_swiftshader_icd.json'))
    env = dict(os.environ, VK_ICD_FILENAMES=icd, VK_DRIVER_FILES=icd)
    with TemporaryDirectory(dir=HERE) as temp:
        cmd = build(Path(temp))
        with sp.Popen(cmd, env=env, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
            failures = verify(proc)
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError(f'Vulkan replay exited with {proc.returncode}')
    if failures:
        raise SystemExit(f'{failures} scalar mismatches over tolerance')


if __name__ == '__main__':
    main()
