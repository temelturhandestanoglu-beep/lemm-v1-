"""AB. Only trusted, pinned SM 6.0 containers. No game paths, filenames, or route table."""
from dataclasses import dataclass
from hashlib import sha1
from pathlib import Path
from struct import pack, unpack_from
from tempfile import TemporaryDirectory

from f_select import require
from o_signature import _ELEMENT, _signature
from packages import kits
from shaders import chunks, run
from u_library import compute_record, digest
from z_select import _parts, _links

POSITION = (b'SV_POSITION', 0)
UV = (b'TEXCOORD', 0)
TARGET = (b'SV_TARGET', 0)


@dataclass(frozen=True)
class Shader:
    data: bytes
    root: bytes
    kind: int
    signature: dict
    alpha: bool


def inspect(blob, *, model=0x60):
    require(model in (0x60,0x62), 'AB unsupported SM')
    parts = _parts(blob)
    dx, psv = (parts[k][1] for k in (b'DXIL', b'PSV0'))
    require(len(dx) >= 28, 'AB program')
    version, words, magic, _, offset, size = unpack_from('<II4sIII', dx)
    kind = version >> 16
    require(kind in (0, 1, 5) and version & 65535 == model and words*4 == len(dx)
            and magic == b'DXIL' and offset == 16 and 4 <= size <= len(dx)-24
            and dx[24:28] == b'BC\xc0\xde', 'AB wrong program framing')
    require(len(psv) >= 36 and psv[28] == kind and
            28 <= unpack_from('<I', psv)[0] <= len(psv)-8, 'AB inconsistent stage')
    if b'RTS0' not in parts:
        return None
    root = parts[b'RTS0'][1]
    require(24 <= len(root) <= 65536 and unpack_from('<I', root)[0] in (1, 2), 'AB root header')
    ins, outs = (parts[k][1] for k in (b'ISG1', b'OSG1'))
    if kind == 5:
        require(ins == outs == pack('<II', 0, 8), 'AB nonempty compute signature')
        return Shader(blob, root, kind, {}, False)
    out = _signature(outs, True)
    if kind == 1:
        require(len(ins) >= 40 and unpack_from('<II', ins) == (1, 8), 'AB VS input count')
        stream, start, index, system, dtype, reg, mask, rw, pad, prec = _ELEMENT.unpack_from(ins, 8)
        require(start == 40 and ins[start:start+12].upper() == b'SV_VERTEXID\0'
                and (stream, index, system, dtype, reg, mask, rw, pad, prec)
                == (0, 0, 6, 1, 0, 1, 1, 0, 0), 'AB need SV_VertexID only')
        require(set(out) <= {POSITION, UV} and out.get(POSITION) == (1, 0, 15, 15),
                'AB fullscreen outputs')
        return Shader(blob, root, kind, out, False)
    inputs = _signature(ins, False)
    require(POSITION in inputs and set(inputs) <= {POSITION, UV} and set(out) == {TARGET}
            and out[TARGET] in ((64, 0, 15, 15), (64, 0, 7, 7)), 'AB pixel signature')
    return Shader(blob, root, kind, inputs, out[TARGET][3] == 15)


def select(blobs, *, model=0x60):
    require(model in (0x60,0x62), 'AB unsupported SM')
    require(type(blobs) is tuple and 1 <= len(blobs) <= 96 and
            all(type(b) is bytes for b in blobs) and sum(map(len, blobs)) <= 16*1024*1024,
            'AB input budget')
    items = [inspect(b,model=model) for b in sorted(blobs, key=digest)]
    require(len(set(map(digest, blobs))) == len(blobs), 'AB duplicate')
    accepted = [s for s in items if s is not None]
    compute, vertex, pixel = ([s for s in accepted if s.kind == k] for k in (5, 1, 0))
    links = []
    for p in pixel:
        matches = [v for v in vertex if v.root == p.root and _links(v.signature, p.signature)]
        if len(matches) == 1:
            links.append((matches[0], p))
    require(len(compute)+8*len(links) <= 192, 'AB output budget')
    # A valid input can still be unused (no partner, or multiple compatible VS).
    used = {s.data for s in compute} | {s.data for pair in links for s in pair}
    return compute, links, len(items)-len(used)


def roots(compute, links):
    # Extract once per distinct RTS0, from opaque shader bytes, not the producer's .rs files.
    pool = {}
    dxc, _ = kits()
    with TemporaryDirectory(dir='.') as tmp:
        src, dest = Path(tmp)/'program.bin', Path(tmp)/'root.rs'
        for item in compute + [s for pair in links for s in pair]:
            if item.root in pool:
                continue
            src.write_bytes(item.data)
            run(dxc, ['/dumpbin', '/extractrootsignature'], src, dest)
            require(chunks(dest) == {b'RTS0': item.root}, 'AB extracted root mismatch')
            pool[item.root] = dest.read_bytes()
    return pool


def graphics(v, p, root, fmt, blend):
    # Known fullscreen profile. Only stage links and the alpha output are read
    # from bytecode. Neither blend intent nor the target format is encoded there.
    body, wire = bytearray(), bytearray()
    for blob in (root, v.data, p.data):
        tag = sha1(blob).digest()
        wire += pack('<cI', b'B', len(blob)+20) + tag + blob
        body += tag
    body += bytes(60+8)
    body += pack('<9IB3x', int(blend), 0, 2 if blend else 5, 6, 1, 2, 6, 1, 0, 15)
    body += bytes(40*7)
    body += pack('<I', 0xffffffff)
    body += pack('<IIIiffIIIII', 3, 1, 1, 0, 0, 0, 1, 0, 0, 0, 0)
    body += pack('<4I2B2x', 0, 0, 8, 0, 255, 255) + pack('<4I', 1, 1, 1, 8)*2
    require(len(body) == 548, 'AB graphics layout')
    body += pack('<I', 0)
    body += pack('<16I', 0, 3, 1, fmt, *([0]*7), 0, 1, 0, 1, 0)
    return bytes(wire + pack('<cI', b'G', len(body)) + body), bytes(body)


def plans(compute, links, pool, alternate):
    # Fixed single-node policy (same for CS and graphics).
    cs = []
    for s in compute:
        data = compute_record(pool[s.root], s.data)[:-8] + pack('<II', 1, 0)
        cs.append((data, data[-48:]))
    require(len({p.root for _, p in links}) == 1, 'AB alternate root domain')
    narrow = [graphics(v, p, pool[p.root], 24, p.alpha) for v,p in links]
    wide = [graphics(v, p, pool[p.root], fmt, blend)
            for fmt in (28, 10, 24, 87) for blend in (False, True) for v,p in links]
    profile = [graphics(v, p, alternate, 24, p.alpha) for v,p in links]
    # AC trades two of the old format slots for a second root and sRGB.
    dual = [graphics(v, p, root, fmt, blend)
            for v,p in links for root in (pool[p.root], alternate)
            for fmt in (24, 29) for blend in (False, True)]
    return {'ab-auto': cs+narrow, 'ab-wide': cs+wide, 'ab-v1': profile, 'ac-dual': cs+dual}
