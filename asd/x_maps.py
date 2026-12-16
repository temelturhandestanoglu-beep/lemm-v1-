"""Phase X. In-memory, synthetic v2 subset with shared VS/PS programs.

The caller pins (ID, stage, SHA-256) independently and checks DXIL/RTS0.
The inventory authenticates programs only. Pin the table separately if the
exact assignment of programs to maps must also be trusted.
"""
from hashlib import sha256
from struct import Struct, pack, unpack_from


_MAPS, _PROGRAMS = 96, 16
_LIMIT = 16 * 1024 * 1024
_LAYOUT = tuple(Struct('<'+fmt) for fmt in ('20s', '20s', '4I', 'QIIB', 'qq', 'I'))


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _items(seq, lo, hi, name):
    _check(type(seq) in (list, tuple) and lo <= len(seq) <= hi, name)


def _key(k):
    _check(type(k) is bytes and len(k) == 20 and any(k), 'invalid ID')
    return k


def _inventory(rows, payloads=False):
    _items(rows, 1, _PROGRAMS, 'program count')
    expected, seen = {}, set()
    for row in rows:
        _items(row, 3, 3, 'program row')
        key, stage, value = row
        _check(_key(key) not in expected, 'duplicate program ID')
        _check(type(stage) is int and stage in (0, 3), 'stage')
        _check(type(value) is bytes, 'program bytes')
        if payloads:
            _check(0 < len(value) <= 1048576, 'program size')
            value = sha256(value).digest()
        _check(len(value) == 32 and value not in seen, 'program digest')
        expected[key] = (stage, value)
        seen.add(value)
    return expected


def encode(entries, maps):
    """Encode fixture programs once, with a preload for each reference."""
    programs = _inventory(entries, payloads=True)
    _items(maps, 1, _MAPS, 'map count')
    lookup = {k: i for i, k in enumerate(programs)}
    code, offset = [], 0
    for _, stage, blob in entries:
        code.append((offset, len(blob), len(blob), stage))
        offset += len(blob)

    names, spans, preloads, indices = {}, [], [], []
    for row in maps:
        _items(row, 2, 2, 'map row')
        name, keys = row
        _check(_key(name) not in names, 'duplicate map ID')
        names[name] = None
        _items(keys, 1, len(programs), 'map size')
        start, count = len(indices), len(keys)
        spans.append((start, count, start, count))
        seen = set()
        for key in keys:
            _check(_key(key) in lookup and key not in seen, 'invalid map member')
            seen.add(key)
            idx = lookup[key]
            indices.append((idx,))
            preloads.append(code[idx][:2])
    _check(len(set(indices)) == len(programs), 'unreferenced program')
    rows = ([(k,) for k in names], [(k,) for k in programs], spans, code, preloads, indices)
    header = bytearray(pack('<I', 2))
    for fmt, table in zip(_LAYOUT, rows):
        header.extend(pack('<i', len(table)))
        for record in table:
            header.extend(fmt.pack(*record))
    _check(len(header)+offset <= _LIMIT, 'table size')
    return b''.join([header] + [blob for _, _, blob in entries])


def read(data, inventory):
    """Require dense spans and the exact pinned set. Both orders are preserved."""
    _check(type(data) is bytes and 4 <= len(data) <= _LIMIT, 'table size')
    _check(unpack_from('<I', data)[0] == 2, 'v2 only')
    expected = _inventory(inventory)
    pos = 4

    def array(fmt, lo, hi):
        nonlocal pos
        _check(pos+4 <= len(data), 'array header')
        n, = unpack_from('<i', data, pos)
        pos += 4
        end = pos+n*fmt.size
        _check(lo <= n <= hi and end <= len(data), 'array length')
        result = list(fmt.iter_unpack(data[pos:end]))
        pos = end
        return result

    n = len(expected)
    maps = array(_LAYOUT[0], 1, _MAPS)
    m = len(maps)
    shaders = array(_LAYOUT[1], n, n)
    spans = array(_LAYOUT[2], m, m)
    code = array(_LAYOUT[3], n, n)
    preloads = array(_LAYOUT[4], max(m, n), m*n)
    indices = array(_LAYOUT[5], len(preloads), len(preloads))

    catalog, offset = {}, 0
    for (key,), (at, count, raw, stage) in zip(shaders, code):
        _check(key in expected and key not in catalog, 'program ID')
        _check(count == raw and 0 < count <= 1048576, 'compressed or invalid size')
        _check(at == offset and pos+at+count <= len(data), 'program range')
        offset += count
        blob = data[pos+at:pos+offset]
        _check(expected[key] == (stage, sha256(blob).digest()), 'program mismatch')
        catalog[key] = (stage, blob)
    _check(pos+offset == len(data), 'trailing bytes')

    members, used, cursor = {}, set(), 0
    for (name,), (start, count, first, length) in zip(maps, spans):
        _check(_key(name) not in members, 'duplicate map ID')
        _check(start == first == cursor and 1 <= count == length <= n, 'map span')
        cursor += count
        _check(cursor <= len(indices), 'index span')
        keys = []
        for p in range(start, cursor):
            idx, = indices[p]
            _check(idx < n and preloads[p] == code[idx][:2], 'index or preload')
            key, = shaders[idx]
            _check(key not in keys, 'duplicate map member')
            keys.append(key)
        members[name] = tuple(keys)
        used.update(keys)
    _check(cursor == len(indices) and len(used) == n, 'unused index or program')
    return catalog, members


def controls(entries, maps):
    """Exercise malformed tables against a trusted synthetic baseline."""
    data = encode(entries, maps)
    inventory = tuple(_inventory(entries, payloads=True).items())
    pins = tuple((key, f, h) for key, (f, h) in inventory)
    catalog, members = read(data, pins)
    _check(list(members.items()) == [(k, tuple(v)) for k, v in maps] and
           [(k, *v) for k, v in catalog.items()] == list(entries), 'round trip')
    rejected = 0

    def reject(bad, trusted=pins):
        nonlocal rejected
        try:
            read(bad, trusted)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError('malformed table accepted')

    def change(at, replacement):
        reject(data[:at]+replacement+data[at+len(replacement):])

    reject(data[:-1])
    reject(data+b'\0')
    reject(data, pins+pins[:1])
    change(0, pack('<I', 3))
    change(len(data)-1, bytes([data[-1] ^ 1]))
    offsets, pos = [], 4
    for fmt in _LAYOUT:
        change(pos, pack('<i', -1))
        change(pos, pack('<i', 0x7fffffff))
        count, = unpack_from('<i', data, pos)
        offsets.append(pos+4)
        pos += 4+fmt.size*count
    names, shaders, spans, code, preloads, indices = offsets
    change(names, bytes(20))
    change(shaders, bytes(20))
    if len(maps) > 1:
        change(names+20, data[names:names+20])
        change(spans+16, pack('<I', 0))
    if len(entries) > 1:
        change(shaders+20, data[shaders:shaders+20])
        change(code+17, pack('<Q', 0))
    change(spans, pack('<I', 1))
    change(spans+4, pack('<I', 0))
    change(spans+8, pack('<I', 1))
    change(spans+12, pack('<I', 0))
    change(code, pack('<Q', 1))
    change(code+12, pack('<I', 0))
    change(code+16, bytes([3-entries[0][1]]))
    change(preloads, pack('<q', -1))
    change(preloads+8, pack('<q', 0))
    change(indices, pack('<I', len(entries)))
    for i, (_, keys) in enumerate(maps):
        if len(keys) > 1:
            first, = unpack_from('<I', data, spans+16*i)
            # Duplicate a member while retaining a matching preload.
            bad = bytearray(data)
            for base, width in ((preloads, 16), (indices, 4)):
                p = base+first*width
                bad[p+width:p+2*width] = data[p:p+width]
            reject(bytes(bad))
            break
    return rejected
