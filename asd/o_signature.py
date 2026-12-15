"""Narrow, offline signature filter for this lab's DXC-generated SM 6.0 blobs.

Only structural checks on the fields used here, not a DXIL validator. Inputs
must already be trusted. No inference from shader names or file ordering.
Layout: https://llvm.org/docs/DirectX/DXContainer.html
"""
from struct import Struct, pack, unpack_from


_ELEMENT = Struct('<6I2BHI')


def _require(test, reason):
    if not test:
        raise ValueError('O ' + reason)


def _parts(blob):
    _require(type(blob) is bytes and 32 <= len(blob) <= 1048576, 'size')
    version, size, count = unpack_from('<III', blob, 20)
    _require(blob[:4] == b'DXBC' and version == 1 and size == len(blob)
             and 5 <= count <= 32 and 32 + 4*count <= size, 'container header')
    parts = {}
    end = 32 + 4*count
    for offset in unpack_from(f'<{count}I', blob, 32):
        _require(offset == end and offset + 8 <= size, 'part offset')
        tag, length = unpack_from('<4sI', blob, offset)
        end = offset + 8 + length
        _require(tag not in parts and 0 < length and end <= size, 'part extent')
        parts[tag] = offset + 8, blob[offset+8:end]
    _require(end == size and {b'DXIL', b'RTS0', b'ISG1', b'OSG1', b'PSV0'} <= parts.keys(),
             'incomplete container')
    return parts


def _signature(part, output):
    _require(len(part) >= 8, 'signature header')
    count, first = unpack_from('<II', part)
    strings = first + count*_ELEMENT.size
    _require(1 <= count <= 4 and first == 8 and strings < len(part), 'signature size')
    sig = {}
    for i in range(count):
        stream, start, index, system, dtype, reg, mask, rw, pad, precision = (
            _ELEMENT.unpack_from(part, first + i*_ELEMENT.size))
        _require(strings <= start < len(part) and
                 (start == strings or part[start-1] == 0), 'semantic offset')
        end = part.find(b'\0', start)
        _require(start < end <= start+32, 'semantic terminator')
        key = part[start:end].upper(), index
        _require(not stream and not pad and not precision and dtype == 3
                 and reg < 4 and key not in sig and 0 < mask <= 15 and rw <= 15,
                 'unsupported signature parameter')
        _require(all(reg != r for _, r, _, _ in sig.values()), 'shared register')
        # DXC encodes never-written lanes on output and read lanes on input.
        _require(not (rw & mask if output else rw & ~mask), 'invalid component access')
        sig[key] = system, reg, mask, mask & ~rw if output else rw
    return sig


def _inspect(blob, stage):
    parts = _parts(blob)
    dx = parts[b'DXIL'][1]
    _require(len(dx) >= 28, 'program header')
    version, words, magic, _, offset, length = unpack_from('<II4sIII', dx)
    _require(version == (stage << 16) | 0x60 and words*4 == len(dx)
             and magic == b'DXIL' and offset == 16 and 4 <= length <= len(dx)-24
             and dx[24:28] == b'BC\xc0\xde', 'stage or program framing')
    psv = parts[b'PSV0'][1]
    _require(len(psv) >= 8, 'PSV header')
    info = unpack_from('<I', psv)[0]
    _require(28 <= info <= len(psv)-8 and psv[28] == stage
             and unpack_from('<I', psv, 4+info)[0] == 0, 'stage or bound resources')
    root = parts[b'RTS0'][1]
    _require(len(root) >= 24, 'empty root header')
    inputs = _signature(parts[b'ISG1'][1], False)
    outputs = _signature(parts[b'OSG1'][1], True)
    pos = (b'SV_POSITION', 0)
    if stage == 1:
        _require(len(inputs) == 4 and all(
            inputs.get((b'ATTRIBUTE', i), ())[:3] == (0, i, mask)
            for i, mask in enumerate((7, 3, 15, 3))), 'vertex layout')
        _require(pos in outputs, 'missing position')
        vary = outputs
    else:
        _require(outputs == {(b'SV_TARGET', 0): (64, 0, 15, 15)}, 'target')
        vary = inputs
    colors = {(b'COLOR', 0), (b'COLOR', 1)}
    uv = (b'TEXCOORD', 0)
    _require(vary.keys() <= colors | {pos, uv} and len(colors & vary.keys()) == 1,
             'varying domain')
    for key, (system, _, mask, active) in vary.items():
        _require(system == int(key == pos) and mask == (3 if key == uv else 15)
                 and (key == pos or active), 'varying shape')
    return root, vary


def embedded(code):
    return _parts(code)[b'RTS0'][1]


def classify(vs: bytes, ps: bytes, *, explicit_vs_roots=None) -> str:
    """Allow surplus VS outputs. A compatible signature cannot prove use."""
    vertex_root, outputs = _inspect(vs, 1)
    pixel_root, inputs = _inspect(ps, 0)
    if explicit_vs_roots is not None:
        # O2 only. _inspect has already rejected every bound resource.
        # Both roots must belong to the two independently built lab layouts.
        _require(len(explicit_vs_roots)==2 and vertex_root in explicit_vs_roots and
                 pixel_root in explicit_vs_roots, 'outside explicit root domain')
    elif vertex_root != pixel_root:
        return 'root'
    for key, (system, reg, mask, read) in inputs.items():
        if not read:
            continue
        source = outputs.get(key)
        if source is None or source[:3] != (system, reg, mask) or read & ~source[3]:
            return 'varying'
    return 'link'


def selftest(vs: bytes, ps: bytes) -> int:
    """Exercise structural rejections on copies of an actual linked pair."""
    _require(classify(vs, ps) == 'link', 'positive control')
    parts = _parts(vs)
    inp = parts[b'ISG1'][0]

    def replace(offset, value):
        return vs[:offset] + value + vs[offset+len(value):]

    malformed = [
        b'', vs[:-1], vs+b'\0', ps, replace(32, pack('<I', 0)),
        replace(36, vs[32:36]), replace(parts[b'RTS0'][0]-8, b'NONE'),
        replace(parts[b'RTS0'][0]-8, b'DXIL'), replace(parts[b'DXIL'][0], pack('<I', 0x60)),
        replace(parts[b'DXIL'][0]+24, b'FAIL'), replace(inp, pack('<I', 0xffffffff)),
        replace(inp+12, pack('<I', 0)), replace(inp+24, pack('<I', 1)),
        replace(inp+32, b'\0'), replace(inp+8, pack('<I', 1)),
    ]
    for i, bad in enumerate(malformed):
        try:
            classify(bad, ps)
        except ValueError as error:
            print('O REJECT', i, str(error))
        else:
            raise ValueError(f'O accepted malformed control {i}')
    return len(malformed)
