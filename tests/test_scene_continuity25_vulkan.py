#!/usr/bin/env python3
"""Dispatch the real opt-in Trust shader on software Vulkan and check R8 history rejection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from scene_continuity25_inputs import Scene, exposure, registration, reprojected, wire

TESTS = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=TESTS.parent, help='checkout supplying production HLSL')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--dxc', type=Path, required=True)
    parser.add_argument('--icd', type=Path, required=True, help='software Vulkan ICD manifest')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    shader = args.root.resolve() / 'OptiScaler/legacy_motion/motion/NrExposureTrust.hlsl'
    spirv = out / 'trust.spv'
    compile_cmd = [args.dxc.resolve(), '-spirv', '-T', 'cs_6_0', '-E', 'Trust', '-O3',
                   '-fspv-use-unknown-image-format', '-fvk-use-dx-layout', '-fvk-u-shift', '8', '0',
                   '-fvk-b-shift', '10', '0', '-fvk-s-shift', '11', '0', shader, '-Fo', spirv]
    subprocess.run(compile_cmd, check=True)
    runner = out / 'dispatch'
    subprocess.run(['c++', '-std=c++20', '-O2', '-I', TESTS.parent/'external/vulkan/include',
                    TESTS/'scene_continuity25_vulkan.cpp', '-l:libvulkan.so.1', '-o', runner], check=True)
    env = dict(os.environ, VK_ICD_FILENAMES=str(args.icd.resolve()))
    env.pop('VK_DRIVER_FILES', None)
    devices = set()
    records = []
    unguarded = {}

    def dispatch(name, scene, guard, samples=None, uniform=None, equal=False, memory=None):
        # Keep entire planes for replay, including the previous dispatch's real R8 history.
        prefix = f'{name}-{guard}'
        src, dst = out / (prefix+'.in'), out / (prefix+'.r8')
        src.write_bytes(scene.encode(guard, bytes(len(scene.now)) if memory is None else memory))
        result = subprocess.run([runner, spirv, str(scene.width), str(scene.height), src, dst],
                                capture_output=True, text=True, env=env, timeout=60)
        if result.returncode:
            raise RuntimeError(prefix + ': ' + result.stdout + result.stderr)
        devices.add(result.stdout.strip())
        mask = dst.read_bytes()
        if len(mask) != len(scene.now):
            raise RuntimeError(prefix + ': incorrect mask extent')
        failures = []
        actual = {}
        for (x, y), expected in (samples or {}).items():
            value = mask[scene.at(x, y)]
            actual[f'{x},{y}'] = value
            if value != expected:
                failures.append(f'({x},{y})={value}, expected {expected}')
        if uniform is not None and mask != bytes([uniform]) * len(mask):
            failures.append(f'expected full mask {uniform}')
        if equal:
            if not guard:
                unguarded[name] = mask
            elif mask != unguarded[name]:
                failures.append('guarded/unguarded planes differ')
        records.append(dict(case=name, guard=guard, samples=actual, mask_sha256=sha(dst),
                            input_sha256=sha(src), count_ge128=sum(v >= 128 for v in mask),
                            extent=[scene.width, scene.height], min_r8=min(mask), max_r8=max(mask),
                            expected_uniform=uniform, compare_unguarded_plane=equal, failures=failures))
        print(prefix, actual, ' | '.join(failures) or 'PASS', flush=True)
        return mask

    a, b, interior = (10, 6), (20, 12), (3, 6)
    for guard in [0, 1]:
        for w, h, target in [(24, 24, (7, 7)), (31, 19, a)]:
            dispatch(f'alias{w}', registration(w, h, target), guard,
                     {target: 218, (2, 6): 0, (w-1, h-1): 0}, equal=True)

        # Independent readback oracles, in guard OFF / ON order.
        for gain, arriving, vacating in [(1.2, (218, 73), (133, 255)),
                                          (.85, (255, 146), (89, 207))]:
            arrived, vacated = arriving[guard], vacating[guard]
            dispatch(f'gain-{gain}', exposure(gain, False), guard, uniform=0)
            dispatch(f'gain-smoke-{gain}', exposure(gain, True), guard, {a: arrived, b: vacated, interior: 0})
            # Wrong vectors on the nine anchors only. The accent's own reprojection stays correct.
            for mode, anchor_flow in [('correct', (-4, 2)), ('flip', (4, -2)), ('double', (-8, 4))]:
                expected = arrived if mode == 'correct' else arriving[0]
                dispatch(f'flow-{mode}-{gain}', reprojected(gain, anchor_flow), guard,
                         {a: expected, interior: 0, (0, 5): 255})

        scene = Scene()
        memory = None
        for label, position, values in [('stable', None, (0, 0)), ('emerge', a, (218, 0)),
                                        ('move', b, (255, 218)), ('clear', None, (128, 255)),
                                        ('clear2', None, (64, 128)), ('clear3', None, (32, 64))]:
            scene.before = scene.now
            scene.now = [scene.background] * len(scene.before)
            if position:
                scene.patch(scene.now, *position, .56)
            memory = dispatch('temporal-'+label, scene, guard,
                              {a: values[0], b: values[1], interior: 0}, memory=memory, equal=True)

        dispatch('first-frame', Scene(history=0), guard, uniform=255)
        dispatch('hard-cut', Scene(cut=1), guard, uniform=255)
        flash = Scene()
        flash.now = [1.] * len(flash.now)
        dispatch('opaque-flash', flash, guard, uniform=255)
        for both in [0, 1]:
            revealed = Scene(depth_both=both)
            revealed.patch(revealed.previous_depth, *a, 1.)
            dispatch(f'revealed-depth-{both}', revealed, guard, {a: 255 if both else 0, interior: 0})
        for dx, values in [(-4, (0, 0, 255, 255, 0)), (0, (255, 255, 0, 0, 0))]:
            dispatch(f'wire-reticle-{dx}', wire(dx), guard,
                     dict(zip([(10, 7), (8, 7), (21, 7), (23, 7), (14, 7)], values)))

    inputs = [shader, shader.with_name('NrLocalConfidence.hlsli'), spirv, args.dxc, args.icd,
              TESTS/'scene_continuity25_inputs.py', TESTS/'scene_continuity25_vulkan.cpp',
              TESTS/'f5_vulkan_dispatch.h', Path(__file__)]
    report = dict(devices=sorted(devices), compile_command=list(map(str, compile_cmd)),
                  hashes={p.name: sha(p) for p in inputs}, cases=records,
                  scope='R8 rejection on synthetic scenes; software Vulkan, no provider or game frames.')
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(any(row['failures'] for row in records))


if __name__ == '__main__':
    raise SystemExit(main())
