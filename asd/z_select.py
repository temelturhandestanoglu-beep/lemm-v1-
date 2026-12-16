"""Z. Infer candidate links from trusted SM 6.0 bytecode alone.

Scope: two interleaved float vertex layouts and a single float4 target.
No assumption about which PS belongs to which VS. Matching signatures do
not imply compatible resource bindings, fixed-function state or actual use.
"""
from struct import pack, unpack_from

from o_signature import _signature


_POS = (b'SV_POSITION', 0)
_VARY = {(b'COLOR', 0): 7, (b'TEXCOORD', 0): 3}


def _check(ok, reason):
    if not ok:
        raise ValueError('Z ' + reason)


def _parts(blob):
    # The sample uses an external root signature. Unlike phase O, RTS0 is
    # not required and PSV0 may list bound resources.
    _check(type(blob) is bytes and 32 <= len(blob) <= 1048576, 'size')
    version, size, n = unpack_from('<III', blob, 20)
    _check(blob[:4] == b'DXBC' and version == 1 and size == len(blob) and
           4 <= n <= 32 and 32+4*n <= size, 'container header')
    parts = {}
    end = 32+4*n
    for at in unpack_from(f'<{n}I', blob, 32):
        _check(at == end and at+8 <= size, 'chunk offset')
        tag, length = unpack_from('<4sI', blob, at)
        end = at+8+length
        _check(tag not in parts and 0 < length and end <= size, 'chunk bounds')
        parts[tag] = at+8, blob[at+8:end]
    _check(end == size and {b'DXIL', b'PSV0', b'ISG1', b'OSG1'} <= parts.keys(),
           'missing signature or program')
    return parts


def _inspect(blob):
    parts = _parts(blob)
    dx = parts[b'DXIL'][1]
    _check(len(dx) >= 28, 'program header')
    version, words, magic, _, offset, length = unpack_from('<II4sIII', dx)
    _check(version in (0x10060, 0x60) and words*4 == len(dx) and magic == b'DXIL'
           and offset == 16 and 4 <= length <= len(dx)-24 and dx[24:28] == b'BC\xc0\xde',
           'VS/PS SM 6.0 required')
    stage = version >> 16
    psv = parts[b'PSV0'][1]
    _check(len(psv) >= 36 and 28 <= unpack_from('<I', psv)[0] <= len(psv)-8
           and psv[28] == stage, 'stage mismatch')
    inputs = _signature(parts[b'ISG1'][1], False)
    outputs = _signature(parts[b'OSG1'][1], True)
    if stage == 1:
        _check(len(inputs) == 2 and inputs.get((b'POSITION', 0), ())[:3] == (0, 0, 15),
               'vertex position')
        layout = next((i for i, (key, mask) in enumerate(_VARY.items())
                       if inputs.get(key, ())[:3] == (0, 1, mask)), None)
        _check(layout is not None, 'vertex attributes')
        _check(outputs.get(_POS) == (1, 0, 15, 15), 'VS position')
        varying = outputs
    else:
        _check(outputs == {(b'SV_TARGET', 0): (64, 0, 15, 15)}, 'pixel target')
        layout, varying = None, inputs
    keys = varying.keys() - {_POS}
    _check(len(keys) == 1 and keys <= _VARY.keys(), 'varying domain')
    if _POS in varying:
        _check(varying[_POS][:3] == (1, 0, 15), 'position signature')
    key, = keys
    system, _, mask, active = varying[key]
    _check(system == 0 and mask == _VARY[key] and active, 'varying format')
    return layout, varying, dx


def _links(outputs, inputs):
    for key, (system, register, mask, used) in inputs.items():
        source = outputs.get(key)
        if source is None or source[:3] != (system, register, mask) or used & ~source[3]:
            return False
    return True


def choose(blobs: tuple[bytes, ...]) -> list[tuple[bytes, bytes, int]]:
    """Return all links, even if multiple VS match the same pixel shader."""
    _check(type(blobs) in (tuple, list) and 1 <= len(blobs) <= 13, 'program count')
    vertex, pixel, seen = [], [], set()
    for blob in blobs:
        layout, varying, program = _inspect(blob)
        _check(program not in seen, 'duplicate program')
        seen.add(program)
        if layout is None:
            pixel.append((blob, varying))
        else:
            vertex.append((blob, layout, varying))
    return sorted(((vs, ps, layout) for vs, layout, outputs in vertex
                   for ps, inputs in pixel if _links(outputs, inputs)),
                  key=lambda row: (row[2], row[0], row[1]))


def controls(blobs):
    """Count negative controls. Check order separately on the positive set."""
    blobs = tuple(blobs)
    baseline = choose(blobs)
    _check(baseline and choose(blobs[::-1]) == baseline and
           choose(blobs[1:]+blobs[:1]) == baseline, 'order dependence or no links')
    vs, ps, _ = baseline[0]
    parts = _parts(vs)
    start = parts[b'ISG1'][0]
    dx = parts[b'DXIL'][0]

    def changed(blob, at, value):
        return blob[:at]+value+blob[at+len(value):]

    invalid = [
        (vs, vs), (b'',), (vs[:-1],), (vs+b'\0',),
        (changed(vs, 32, pack('<I', 0)),),
        (changed(vs, start-8, b'NONE'),),
        (changed(vs, dx, pack('<I', 0x10061)),),
        (changed(vs, dx, pack('<I', 0x60)),),
        (changed(vs, start, pack('<I', 0xffffffff)),),
        (changed(vs, start+12, pack('<I', 0)),),
        (changed(vs, start+24, pack('<I', 1)),),
        (changed(vs, start+32, b'\0'),),
    ]
    for batch in invalid:
        try:
            choose(batch)
        except ValueError:
            continue
        raise AssertionError('Z malformed control accepted')

    # A register change preserves a well-formed signature but breaks linkage.
    _, inputs, _ = _inspect(ps)
    row = next(i for i, key in enumerate(inputs) if key != _POS)
    address = _parts(ps)[b'ISG1'][0]+8+32*row+20
    other = 2 if unpack_from('<I', ps, address)[0] != 2 else 3
    shifted = changed(ps, address, pack('<I', other))
    _check(not choose((vs, shifted)), 'register mismatch linked')
    return len(invalid)+1
