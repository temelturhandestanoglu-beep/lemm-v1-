"""Strict loose v2 subset. Inventory never implies PSO compatibility.

The reader has no built-in native decoder. Only the pinned offline experiment
provides one. Repacking requires a separate, exact lab program inventory.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import re
from struct import unpack_from

from ue_inputs import Budget, Reader, FORMATS, MAX_RAW, MAX_BYTES, _library, require
from u_fixture import table

KINDS = {0:1, 3:0, 4:2, 5:5, 1:13, 7:6, 8:6, 9:6}
MAX_TOTAL = 256 << 20


def _distinct(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), 'duplicate-field')
    return result


def _maps(meta, expected):
    require(type(meta) is bytes and 0 < len(meta) <= 2 << 20, 'metadata-size')
    try:
        data = json.loads(meta.decode('utf-8-sig'), object_pairs_hook=_distinct)
    except RecursionError as exc:
        raise ValueError('nested-metadata') from exc
    require(isinstance(data, dict) and type(data.get('AssetInfoVersion')) is int and
            data['AssetInfoVersion'] == 2, 'asset-version')
    rows = data.get('ShaderCodeToAssets')
    require(isinstance(rows,list) and len(rows) == len(expected), 'asset-count')
    ids = set()
    for row in rows:
        require(isinstance(row,dict), 'asset-row')
        key, assets = row.get('ShaderMapHash'), row.get('Assets')
        require(isinstance(key,str) and re.fullmatch('[0-9A-Fa-f]{40}', key) and
                isinstance(assets,list) and assets and all(isinstance(a,str) and a for a in assets),
                'asset-id')
        ids.add(bytes.fromhex(key))
    require(ids == expected, 'wrong-asset-map')


def _extent(raw, freq):
    # Walk the observed resource table, never search for the first DXBC bytes.
    tail, = unpack_from('<I', raw, len(raw)-4)
    end = len(raw)-tail
    require(4 <= tail and end >= 60, 'wrapper')
    off = 4
    for _ in range(6):
        require(off+4 <= end, 'resource-table')
        off += 4+4*unpack_from('<I',raw,off)[0]
    if freq in (7,8,9):
        for _ in range(3):
            require(off+4 <= end, 'library-name')
            n, = unpack_from('<I',raw,off)
            off += 4+n
            require(off <= end and (not n or raw[off-1] == 0), 'library-string')
        off += 8
    require(off+32 <= end and raw[off:off+4] == b'DXBC', 'program-boundary')
    at, tags = end, set()
    while at < len(raw)-4:
        require(at+5 <= len(raw)-4, 'optional-header')
        key,n = unpack_from('<BI',raw,at)
        at += 5+n
        require(at <= len(raw)-4 and key not in tags, 'optional-field')
        tags.add(key)
    return off, end


def _program(raw, freq):
    require(len(raw) >= 64, 'short-envelope')
    off, end = _extent(raw, freq)
    version, length, count = unpack_from('<III', raw, off+20)
    pos = 32+4*count
    require(version == 1 and off+length == end and 0 < count <= 64 and pos <= length, 'container')
    parts = {}
    for i in range(count):
        at, = unpack_from('<I', raw, off+32+4*i)
        require(at == pos and pos+8 <= length, 'part-offset')
        tag, n = unpack_from('<4sI', raw, off+pos)
        pos += 8+n
        require(tag not in parts and pos <= length, 'part-extent')
        parts[tag] = raw[off+pos-n:off+pos]
    programs = [k for k in (b'DXIL', b'SHDR', b'SHEX') if k in parts]
    require(pos == length and len(programs) == 1, 'program-count')
    tag, = programs
    body = parts[tag]
    require(len(body) >= 8, 'short-program')
    token, words = unpack_from('<II',body)
    kind, model = token >> 16, token & 65535
    require(words*4 == len(body) and KINDS.get(freq) == kind, 'program-kind')
    if tag == b'DXIL':
        require(len(body) >= 28 and 0x60 <= model <= 0x69, 'shader-model')
        magic, _, start, size = unpack_from('<4sIII',body,8)
        require(magic == b'DXIL' and start == 16 and body[24:28] == b'BC\xc0\xde' and
                4 <= size <= len(body)-24 and len(body)-24-size <= 3, 'bitcode')
        if b'PSV0' in parts:
            psv = parts[b'PSV0']
            require(len(psv) >= 36 and 28 <= unpack_from('<I',psv)[0] <= len(psv)-8
                    and psv[28] == kind, 'psv-stage')
    else:
        require(model == 0x50 and kind in (0,1,2,5), 'legacy-version')
    return raw[off:end], model, b'RTS0' in parts


def _read(blob, meta, decode, pins=None):
    require(type(blob) is bytes and 0 < len(blob) <= MAX_BYTES, 'archive-size')
    layout = {}
    ids = _library(Reader(BytesIO(blob),len(blob),Budget()), {}, details=layout)
    _maps(meta, layout['maps'])
    def records():
        return FORMATS[3].iter_unpack(layout['code'])
    start = layout['start']
    total = 0
    for offset, stored, raw, freq in records():
        total += raw
        require(freq in KINDS and raw <= MAX_RAW and total <= MAX_TOTAL, 'program-budget-or-stage')
        if stored < raw:
            require(decode is not None and stored >= 2 and
                    blob[start+offset:start+offset+2] == b'\x8c\x0a', 'unsupported-codec')
    if pins is not None:
        require(len(pins) == len(ids) and set(pins) == ids.keys() and total <= 16 << 20,
                'unverified-inventory')
    found, output, stages = {}, [], Counter()
    stats = dict(maps=len(layout['maps']), shaders=len(ids), compressed=0,
                 decoded_bytes=total, roots=0, sm5=0, sm6=0)
    for i,(offset, stored, raw, freq) in enumerate(records()):
        key = layout['ids'][20*i:20*i+20]
        payload = blob[start+offset:start+offset+stored]
        if stored < raw:
            payload = decode(payload,raw)
            stats['compressed'] += 1
        require(type(payload) is bytes and len(payload) == raw, 'decoder-length')
        program, model, root = _program(payload, freq)
        found[key] = freq, sha256(program).digest()
        stats['sm5' if model == 0x50 else 'sm6'] += 1
        stats['roots'] += int(root)
        stages[freq] += 1
        if pins is not None:
            require(found[key] == pins[key], 'unverified-program')
            output.append((key,freq,program))
    stats['stages'] = dict(sorted(stages.items()))
    return stats, found, output


def inspect(blob, meta, decode=None):
    stats, ids, _ = _read(blob, meta, decode)
    return stats, ids


def repack(blob, meta, inventory):
    """Lab bridge. Accept only uncompressed wrappers of independently pinned shaders."""
    pins = {key:(freq,digest) for key,freq,digest in inventory}
    require(len(pins) == len(inventory), 'duplicate-pin')
    return table(_read(blob, meta, None, pins)[2])
