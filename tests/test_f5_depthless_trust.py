#!/usr/bin/env python3
"""Replay the three production Trust entry points on software Vulkan against a pinned source baseline."""
import argparse
import json
import os
from pathlib import Path
import random
import struct
import subprocess

from scene_continuity25_inputs import exposure, reprojected

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('OptiScaler/legacy_motion/motion')
BASELINE = '8a3e38f94e4918622c2fc57006a989aaa34d1c7a'
SHADERS = ['TrustMask_Hlsl.h', 'NrTrust.hlsl', 'NrExposureTrust.hlsl']


def read_source(name, baseline):
    path = SOURCE / name
    if baseline:
        return subprocess.check_output(['git', 'show', f'{baseline}:{path}'], cwd=ROOT, text=True)
    return (ROOT / path).read_text()


def observe_depth_reads(shader):
    # Instrument a separate build. The unmodified production builds supply the parity oracle.
    token = 'RWByteAddressBuffer Counter : register(u1);'
    for texture in ['DepthBefore', 'DepthNow']:
        shader = shader.replace(texture + '.Load(', 'Observe' + texture + '(')
    observers = ''.join(
        f'\nfloat Observe{texture}(int3 coord) {{ Counter.InterlockedAdd(4,1); return {texture}.Load(coord); }}'
        for texture in ['DepthBefore', 'DepthNow'])
    if shader.count(token) != 1:
        raise ValueError('missing Trust counter')
    return shader.replace(token, token + observers)


def build_shader(args, folder, name, baseline, instrumented):
    shader = read_source(name, baseline)
    if name.endswith('.h'):
        shader = shader.split('R"HLSL(', 1)[1].split(')HLSL"', 1)[0]
    (folder / 'NrLocalConfidence.hlsli').write_text(read_source('NrLocalConfidence.hlsli', baseline))
    stem = Path(name).stem + ('-observed' if instrumented else '')
    path, spirv = folder / (stem + '.hlsl'), folder / (stem + '.spv')
    path.write_text(observe_depth_reads(shader) if instrumented else shader)
    subprocess.run([args.dxc, '-spirv', '-T', 'cs_6_0', '-E', 'Trust', '-O3',
                    '-fspv-use-unknown-image-format', '-fvk-use-dx-layout', '-fvk-u-shift', '8', '0',
                    '-fvk-b-shift', '10', '0', '-fvk-s-shift', '11', '0', path, '-Fo', spirv], check=True)
    return spirv


def make_scene(case):
    scene = exposure(1.2, True) if case % 2 == 0 else reprojected(.85, (-4, 2))
    scene.depth_both = (case // 2) % 2
    scene.cut, scene.history = int(case >= 12), int(case != 11)
    rng = random.Random(case)
    depths = [1., 2., 6., 1e6] if scene.depth_both else [float('nan'), 1e6]
    scene.depth = [rng.choice(depths) for _ in scene.flow]
    scene.previous_depth = [rng.choice(depths) for _ in scene.flow]
    raw = bytearray(scene.encode(case % 2, bytes(rng.randrange(256) for _ in scene.flow)))
    struct.pack_into('<I', raw, 52, case % 6)  # debugView, zero is the normal output
    return scene, raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--baseline', default=BASELINE)
    parser.add_argument('--dxc', required=True, type=Path)
    parser.add_argument('--icd', required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, VK_ICD_FILENAMES=str(args.icd.resolve()))
    env.pop('VK_DRIVER_FILES', None)
    runner = out / 'dispatch'
    subprocess.run(['c++', '-std=c++20', '-O2', '-I' + str(ROOT/'external/vulkan/include'),
                    ROOT/'tests/scene_continuity25_vulkan.cpp', '-l:libvulkan.so.1', '-o', runner], check=True)
    results = []
    for name in SHADERS:
        for observed in [False, True]:
            shaders = []
            for version, baseline in [('original', args.baseline), ('current', None)]:
                folder = out / version
                folder.mkdir(exist_ok=True)
                shaders.append(build_shader(args, folder, name, baseline, observed))
            # Paired observations cover real depth and absent depth, always with history and an in-bounds interior.
            for case in ([0, 2] if observed else range(14)):
                scene, data = make_scene(case)
                prefix = f'{Path(name).stem}-{case}-' + ('observed' if observed else 'plain')
                source = out / (prefix + '.in')
                source.write_bytes(data)
                planes, counters = [], []
                for shader in shaders:
                    mask = shader.parent / (prefix + '.r8')
                    counter = mask.with_suffix('.bin')
                    subprocess.run([runner, shader, str(scene.width), str(scene.height), source, mask, counter],
                                   env=env, check=True, capture_output=True, timeout=60)
                    planes.append(mask.read_bytes())
                    counters.append(struct.unpack('<II', counter.read_bytes()))
                same_output = len(planes[0]) == scene.width * scene.height and planes[0] == planes[1]
                same_rejection = counters[0][0] == counters[1][0]
                before, after = counters[0][1], counters[1][1]
                cost_ok = before == after == 0
                if observed:
                    cost_ok = before > 0 and after == (before if scene.depth_both else 0)
                results.append(dict(shader=name, case=case, observed=observed, depth_both=scene.depth_both,
                                    same_output=same_output, same_rejection=same_rejection,
                                    original_reads=before, current_reads=after, cost_ok=cost_ok))
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
    failures = [row for row in results if not all(row[k] for k in ['same_output', 'same_rejection', 'cost_ok'])]
    if failures:
        raise SystemExit(json.dumps(failures, indent=2))
    print(f'PASS {len(results)} software Vulkan source comparisons')


if __name__ == '__main__':
    main()
