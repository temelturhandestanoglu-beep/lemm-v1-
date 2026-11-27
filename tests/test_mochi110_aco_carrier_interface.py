#!/usr/bin/env python3
"""Reflect pinned v0.1.0 temporal shader interfaces and splice their actual accelerated ACO records.

This is an asset/CPU contract test, not Windows-driver execution or an image-quality measurement.
The native fp32 carrier differs from the h16 shader in image format and local size; the existing
ordinary alias already uses that carrier. We prove acceleration adds no new interface difference,
and the production PAL splice keeps the accelerated code and its original dispatch dimensions.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fnv(data):
    h = 1469598103934665603
    for byte in data:
        h = ((h ^ byte) * 1099511628211) & 0xffffffffffffffff
    return h


def reflect(data):
    assert len(data) >= 20 and len(data) % 4 == 0, 'invalid SPIR-V size'
    words = struct.unpack('<' + 'I' * (len(data) // 4), data)
    assert words[0] == 0x07230203, 'invalid SPIR-V magic'
    types, constants, decorations, members, variables, local = {}, {}, {}, {}, [], []
    at = 5
    while at < len(words):
        length, op = words[at] >> 16, words[at] & 0xffff
        assert length > 0 and at + length <= len(words), 'invalid SPIR-V instruction'
        a = words[at + 1:at + length]
        if 19 <= op <= 39:
            assert a[0] not in types, 'duplicate SPIR-V type'
            types[a[0]] = (op, a[1:])
        elif op == 43:
            constants[a[1]] = a[2:]
        elif op == 59:
            variables.append(a[:3])
        elif op == 71:
            decorations.setdefault(a[0], []).append(a[1:])
        elif op == 72:
            members.setdefault((a[0], a[1]), []).append(a[2:])
        elif op == 16 and len(a) == 5 and a[1] == 17:
            local.append(tuple(a[2:]))
        at += length
    assert len(local) == 1, 'exactly one literal local size required'

    def norm(t):
        op, a = types[t]
        if op in (20, 21, 22, 26):
            inner = tuple(a)
        elif op in (23, 24, 25):
            inner = (norm(a[0]), *a[1:])
        elif op in (27, 29):
            inner = (norm(a[0]),)
        elif op == 28:
            inner = (norm(a[0]), constants[a[1]])
        elif op == 30:
            inner = tuple((norm(x), tuple(sorted(members.get((t, i), [])))) for i, x in enumerate(a))
        elif op == 32:
            inner = (a[0], norm(a[1]))
        else:
            raise AssertionError(f'unhandled interface type {op}')
        return (op, inner, tuple(sorted(decorations.get(t, []))))

    def descriptor_kind(pointer):
        op, args = types[pointer]
        assert op == 32
        storage, pointee = args
        kind, shape = types[pointee]
        if storage == 12:
            return 'storage-buffer'
        if storage == 2 and kind == 30:
            return 'storage-buffer' if (3,) in decorations.get(pointee, []) else 'uniform-buffer'
        if storage == 0 and kind == 27:
            return 'combined-image-sampler'
        if storage == 0 and kind == 25:
            return 'storage-image' if shape[5] == 2 else 'sampled-image'
        raise AssertionError(f'unhandled descriptor storage/type {storage}/{kind}')

    descriptors, kinds, pushes, image_formats = [], set(), [], set()
    for pointer, identity, storage in variables:
        decor = {d[0]: d[1:] for d in decorations.get(identity, [])}
        if storage == 9:
            pushes.append(norm(pointer))
        if 33 in decor:
            assert 34 in decor, 'descriptor set missing'
            slot = (decor[34][0], decor[33][0])
            descriptors.append((slot, norm(pointer)))
            kinds.add((*slot, descriptor_kind(pointer)))
            _, (_, pointee) = types[pointer]
            image_op, image_shape = types[pointee]
            if image_op == 27:
                image_op, image_shape = types[image_shape[0]]
            if image_op == 25:
                image_formats.add((*slot, image_shape[6]))
    assert len(pushes) == 1
    pointer_shape = pushes[0]
    struct_shape = pointer_shape[1][1]
    assert struct_shape[0] == 30 and len(struct_shape[1]) == 32, 'temporal push layout changed'
    offsets = []
    for member, decor in struct_shape[1]:
        assert member[0] in (21, 22) and member[1][0] == 32, 'unexpected temporal push scalar'
        offsets.append(next(d[1] for d in decor if d[0] == 35))
    assert offsets == list(range(0, 128, 4)), 'temporal push offsets changed'
    return dict(local=local[0], descriptors=sorted(descriptors, key=repr), kinds=sorted(kinds),
                push=pushes[0], push_bytes=128, image_formats=sorted(image_formats))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', required=True, type=Path, help='pinned official dlssnr-amd directory')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    assets, out = args.assets.resolve(), args.out.resolve()
    if out.is_relative_to(ROOT) or out.is_relative_to(assets) or ROOT.is_relative_to(out) or assets.is_relative_to(out):
        parser.error('output must be disjoint from source and input assets')
    if out.exists() and any(out.iterdir()):
        parser.error('--out must be new or empty')
    out.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    catalog_file = ROOT / 'provenance/mochi110-assets.json'
    catalog = json.loads(catalog_file.read_text())
    assert catalog['upstream_commit'] == 'a0b75c37f9cb78d59fee830301607f1a5f72c875'
    source_paths = [Path(__file__), ROOT / 'tests/mochi110_aco_carrier.cpp', catalog_file,
                    ROOT / 'tests/mochizuki_pal20_fixtures.hpp',
                    ROOT / 'third_party/mochizuki/windows/src/core/nr_pal_binary.hpp',
                    ROOT / 'third_party/mochizuki/windows/src/core/nr_path_u8.hpp',
                    ROOT / 'third_party/mochizuki/windows/src/core/nr_pipeline_binary.hpp',
                    ROOT / 'third_party/mochizuki/windows/shaders/rdna4/pipelines.json',
                    ROOT / 'third_party/mochizuki/windows/shaders/rdna4/fswin_t.comp',
                    ROOT / 'third_party/mochizuki/windows/build/build_network.py']
    source_hashes = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in source_paths}
    inputs = {}

    def read(rel):
        data = (assets / rel).read_bytes()
        expected = catalog['files']['dlssnr-amd/' + rel]
        assert len(data) == expected['bytes'] and sha(data) == expected['sha256'], f'unpinned asset {rel}'
        inputs[rel] = dict(bytes=len(data), sha256=sha(data))
        return data

    table = json.loads((ROOT / 'third_party/mochizuki/windows/shaders/rdna4/pipelines.json').read_text())
    assert table['style_grade']['add'] == ['NR_STYLE_GRADE=1']
    assert table['style_grade']['accel_add'] == ['NR_STYLE_GRADE=2']
    aliases = dict(line.split() for line in read('aco/shell-aliases.txt').decode().splitlines() if line.strip())
    assert aliases['temporal_post_fp32h16_grade.spv'] == 'temporal_post_fp32_grade.spv'
    assert aliases['temporal_post_fp32hp_grade.spv'] == 'temporal_post_fp32_grade.spv'
    names = ('temporal_post_fp32_grade_accel.spv', 'temporal_post_fp32h16_grade_accel.spv',
             'temporal_post_fp32hp_grade_accel.spv')
    paths = sorted(p[len('dlssnr-amd/'):] for p in catalog['files']
                   if p.startswith('dlssnr-amd/') and Path(p).name in names)
    assert len(paths) == 28, 'pinned temporal acceleration asset coverage changed'
    native = reflect(read('shaders/temporal/temporal_post_fp32_grade.spv'))
    rows, record_checks = [], {}
    for rel in paths:
        ordinary_rel = rel.replace('_grade_accel.spv', '_grade.spv')
        accelerated, ordinary = read(rel), read(ordinary_rel)
        ai, oi = reflect(accelerated), reflect(ordinary)
        assert accelerated != ordinary, f'not distinct acceleration input: {rel}'
        assert ai == oi, f'acceleration changed the shader interface: {rel}'
        alias_candidate = Path(rel).name == 'temporal_post_fp32h16_grade_accel.spv'
        if alias_candidate:
            assert ai['kinds'] == native['kinds'] and ai['push'] == native['push'], f'native descriptor/push layout mismatch: {rel}'
        h, oh = fnv(accelerated), fnv(ordinary)
        records = []
        for directory in ('aco/records', 'aco/int4/records'):
            rr, ore = f'{directory}/{h:016x}.nrp', f'{directory}/{oh:016x}.nrp'
            if 'dlssnr-amd/' + rr in catalog['files']:
                read(rr); read(ore)
                record_checks[rr] = (rr, ore, f'{h:016x}', *map(str, ai['local']))
                records.append(rr)
        assert records or rel == 'shaders/temporal/temporal_post_fp32_grade_accel.spv', f'missing accelerated ACO record: {rel}'
        rows.append(dict(shader=rel, ordinary_shader=ordinary_rel, interface_equal=True,
                         new_alias_candidate=alias_candidate,
                         native_descriptor_types_equal=ai['kinds'] == native['kinds'],
                         additional_descriptors=sorted(set(ai['kinds']) - set(native['kinds'])),
                         native_push_equal=ai['push'] == native['push'],
                         image_formats=ai['image_formats'], native_image_formats=native['image_formats'],
                         local=ai['local'], native_local=native['local'], push_bytes=ai['push_bytes'],
                         accelerated_records=records,
                         format_contract='Full descriptor/image-format reflection equals the ordinary variant; '
                                         'native carrier uses the existing ordinary alias contract.'))
    assert len(record_checks) == 9, 'accelerated record coverage changed'
    exe = out / 'pal-carrier'
    command = [os.environ.get('CXX', 'g++'), '-std=c++20', '-O1', '-g', '-fsanitize=undefined',
               '-fno-sanitize-recover=all', '-I' + str(ROOT),
               str(ROOT / 'tests/mochi110_aco_carrier.cpp'), '-o', str(exe)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    runs = []
    if compiled.returncode == 0:
        for rr, ore, h, x, y, z in record_checks.values():
            cmd = [str(exe), str(assets / rr), str(assets / ore), h, x, y, z]
            run = subprocess.run(cmd, capture_output=True, text=True)
            runs.append(dict(command=cmd, exit_code=run.returncode, stdout=run.stdout, stderr=run.stderr))
            print(run.stdout + run.stderr, end='')
    unchanged = (all(sha(p.read_bytes()) == source_hashes[str(p.relative_to(ROOT))] for p in source_paths)
                 and all(sha((assets / p).read_bytes()) == row['sha256'] for p, row in inputs.items()))
    report = dict(passed=compiled.returncode == 0 and len(runs) == 9 and all(r['exit_code'] == 0 for r in runs) and unchanged,
                  scope=__doc__, upstream_commit=catalog['upstream_commit'], sources=source_hashes,
                  inputs=inputs, unchanged=unchanged, shaders=rows, shader_count=len(rows),
                  record_count=len(runs), pal_layout_count=2 * len(runs), compile_command=command,
                  compile_exit=compiled.returncode, runs=runs, duration_seconds=time.monotonic() - start,
                  gpu_executed=False, windows_executed=False, physical_speedup_measured=False)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(('PASS' if report['passed'] else 'FAIL') + f' {len(rows)} shader pairs / {len(runs)} accelerated records / {2*len(runs)} PAL layouts')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
