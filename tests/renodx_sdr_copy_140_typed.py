"""Retype known storage descriptors in copied test-only SPIR-V for SwiftShader.

No shader arithmetic/control instructions are modified. The production files are
read only. Images must be directly loaded globals in these particular modules.
"""
from pathlib import Path
import struct
import sys

RGBA32F, RGBA16F, RGBA8, RG32F = 1, 2, 4, 6


def typed_module(data, storage_formats):
    words = list(struct.unpack(f'<{len(data)//4}I', data))
    header = words[:5]
    ins = []
    i = 5
    while i < len(words):
        count, op = words[i] >> 16, words[i] & 65535
        ins.append((op, words[i+1:i+count]))
        i += count
    images = {a[0]: a for op, a in ins if op == 25 and a[6:8] == [2, 0]}
    pointers = {a[0]: a for op, a in ins if op == 32 and a[2] in images}
    variables = {a[1]: a[0] for op, a in ins if op == 59 and a[0] in pointers}
    bindings = {a[0]: a[2] for op, a in ins if op == 71 and a[1] == 33 and a[0] in variables}
    assert set(bindings) == set(variables)
    assert set(bindings.values()) == set(storage_formats)
    if not variables:
        return data

    def new_id():
        id = header[3]
        header[3] += 1
        return id

    image_decls, pointer_decls, variable_types = {}, {}, {}
    for var, pointer in variables.items():
        image = pointers[pointer][2]
        fmt = storage_formats[bindings[var]]
        if (image, fmt) not in image_decls:
            decl = images[image].copy()
            decl[0], decl[7] = new_id(), fmt
            image_decls[image, fmt] = decl
        new_image = image_decls[image, fmt][0]
        if (pointer, fmt) not in pointer_decls:
            pointer_decls[pointer, fmt] = [new_id(), pointers[pointer][1], new_image]
        variable_types[var] = new_image, pointer_decls[pointer, fmt][0]
    transformed = []
    for op, a in ins:
        if op == 17 and a[0] in (55, 56):
            continue
        if op == 25 and a[0] in images:
            transformed.extend((25, decl) for (id, _), decl in image_decls.items() if id == a[0])
            continue
        if op == 32 and a[0] in pointers:
            transformed.extend((32, decl) for (id, _), decl in pointer_decls.items() if id == a[0])
            continue
        if op == 59 and a[1] in variable_types:
            a[0] = variable_types[a[1]][1]
        if op == 61 and a[2] in variable_types:
            a[0] = variable_types[a[2]][0]
        transformed.append((op, a))
    assert [op for op, _ in ins if op in (98, 99)] == [op for op, _ in transformed if op in (98, 99)]
    return struct.pack('<' + 'I' * (len(header) + sum(len(a)+1 for _, a in transformed)),
                       *header, *(word for op, a in transformed for word in [((len(a)+1) << 16) | op, *a]))


def convert(src, out, decoded):
    formats = {
        'legacy_apply': {4: decoded, 5: RGBA32F},
        'legacy_decode': {4: decoded},
        'legacy_encode': {4: RGBA16F},
        'legacy_reduce': {4: decoded, 5: RGBA32F},
        'legacy_reduce_unshaped': {5: RGBA32F},
        'look_band': {6: RGBA32F, 7: RGBA32F, 8: RG32F, 9: RG32F},
        'look_compose': {5: RGBA16F, 6: RGBA32F, 8: RG32F},
        'look_upsample': {10: RGBA16F, 11: RGBA16F},
        'v6_autoscale': {4: RGBA32F, 5: RGBA32F},
        'v6_commit': {4: decoded, 5: RGBA32F},
        'v6_commit_exposure': {4: decoded, 5: RGBA32F},
        'v6_encode': {4: RGBA16F},
        'v6_exposure_scale': {4: RGBA32F, 5: RGBA32F},
        'v6_linearize': {4: RGBA16F},
        'v6_pedestal_reduce': {4: RGBA32F},
        'v6_pedestal_reduce_unshaped': {4: RGBA32F},
        'v6_resolve': {4: RGBA16F},
        'v6_resolve_commit': {4: decoded},
    }
    out.mkdir(parents=True, exist_ok=True)
    for file in sorted(src.glob('*.spv')):
        name = file.stem.removeprefix('renodx_')
        (out / file.name).write_bytes(typed_module(file.read_bytes(), formats.get(name, {})))


if __name__ == '__main__':
    src, root = map(Path, sys.argv[1:])
    convert(src, root / 'rgba8', RGBA8)
    convert(src, root / 'rgba16f', RGBA16F)
