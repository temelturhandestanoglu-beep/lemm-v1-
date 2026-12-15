"""Phase U: in-memory input gate for the lab's synthetic, uncompressed v2 subset.

No paths, filesystem search, game packages, decompression or key extraction.
The v2 table order is documented in NOTICE. The payload convention here is
deliberately stricter than UE: naked DXIL with no UE prefix or trailing data.
"""
from dataclasses import dataclass
from hashlib import sha1, sha256
from struct import Struct, pack, unpack_from

from ue28 import parse
from ue_translate import graphics


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return sha256(b).digest()


STAGES = {0: 1, 3: 0, 5: 5}  # Lab frequency -> DXIL shader kind
LIMIT = 16 * 1024 * 1024


def program(blob, freq):
    # Only framing and stage checks. DXC reflection checks bindings later.
    check(freq in STAGES, 'frequency')
    check(32 <= len(blob) <= 1048576 and blob[:4] == b'DXBC', 'payload wrapper')
    version, size, n = unpack_from('<III', blob, 20)
    check(version == 1 and size == len(blob) and 2 <= n <= 32 and 32+4*n <= size, 'container')
    end = 32+4*n
    parts = {}
    for at in unpack_from(f'<{n}I', blob, 32):
        check(at == end and at+8 <= size, 'chunk offset')
        tag, length = unpack_from('<4sI', blob, at)
        end = at+8+length
        check(end <= size and tag not in parts, 'chunk span')
        parts[tag] = blob[at+8:end]
    check(end == size and b'RTS0' not in parts, 'root policy')
    dx, psv = parts.get(b'DXIL', b''), parts.get(b'PSV0', b'')
    check(len(dx) >= 28 and len(psv) >= 32, 'DXIL parts')
    sv, words, magic, _, offset, length = unpack_from('<II4sIII', dx)
    check(words*4 == len(dx) and magic == b'DXIL' and offset == 16 and
          4 <= length <= len(dx)-24 and dx[24:28] == b'BC\xc0\xde', 'DXIL layout')
    check(sv == (STAGES[freq] << 16 | 0x60) and psv[28] == STAGES[freq], 'stage')


def read_library(data):
    check(type(data) is bytes and 4 <= len(data) <= LIMIT, 'size')
    check(unpack_from('<I', data)[0] == 2, 'v2 only')
    pos = 4

    def array(fmt):
        nonlocal pos
        item = Struct('<'+fmt)
        check(pos+4 <= len(data), 'array header')
        n, = unpack_from('<i', data, pos)
        pos += 4
        end = pos + n*item.size
        check(1 <= n <= 96 and end <= len(data), 'array length')
        items = list(item.iter_unpack(data[pos:end]))
        pos = end
        return items

    maps, shaders, spans, code, preloads, indices = (
        array(f) for f in ('20s', '20s', '4I', 'QIIB', 'qq', 'I'))
    n = len(shaders)
    check(all(len(x) == n for x in (maps, spans, code, preloads, indices)), 'parallel counts')
    for hashes in (maps, shaders):
        check(len(set(hashes)) == n and (bytes(20),) not in hashes, 'ambiguous ID')
    catalog = {}
    offset = 0
    for i, (key,) in enumerate(shaders):
        at, count, raw, freq = code[i]
        check(count == raw, 'compressed')
        check(spans[i] == (i, 1, i, 1) and indices[i] == (i,), 'map profile')
        check(at == offset and preloads[i] == (at, count), 'payload span')
        offset += count
        check(0 < count <= 1048576 and pos+offset <= len(data), 'payload bounds')
        blob = data[pos+at:pos+offset]
        program(blob, freq)
        catalog[key] = (freq, blob)
    check(pos+offset == len(data), 'trailing bytes')
    return catalog


@dataclass(frozen=True)
class Profile:
    # Supplied by the trusted fixture generator, not computed from the input
    # by the consumer. A real publisher trust path has not been established.
    build: bytes
    cache: bytes
    inventory: tuple   # sorted (opaque ID, frequency, SHA256(container))
    depth: int


@dataclass(frozen=True)
class Plan:
    compute: tuple     # (opaque ID, bytecode)
    draws: tuple       # (parsed state, vertex bytecode, pixel bytecode, DSV)
    excluded: tuple    # reason for each known but unresolved graphics row

    def roots(self):
        return sorted({(cs,) for _, cs in self.compute} |
                      {(vs, ps) for _, vs, ps, _ in self.draws}, key=lambda k: tuple(map(digest, k)))


def resolve(profile, build, libraries, cache, limit=192):
    check(len(build) == 32 and build == profile.build, 'build')
    check(profile.depth in (0, 24, 32), 'depth policy')
    check(0 < limit <= 192 and len(libraries) <= 4, 'budget')
    known = {k: (f, h) for k, f, h in profile.inventory}
    check(0 < len(known) == len(profile.inventory) <= 96, 'inventory')
    catalog = {}
    for library in libraries:
        for key, (freq, blob) in read_library(library).items():
            check(key not in catalog, 'repeated source')
            check(known.get(key) == (freq, digest(blob)), 'unapproved mapping')
            catalog[key] = (freq, blob)
    check(len({digest(b) for _, b in catalog.values()}) == len(catalog), 'ambiguous payload')
    compute = tuple(sorted((k, code) for k, (f, code) in catalog.items() if f == 5))
    draws, excluded, seen = [], [], set()
    if cache is not None:
        check(type(cache) is bytes and len(cache) <= 74+527*128 and digest(cache) == profile.cache,
              'cache revision')
        for row in parse(cache):
            unique = (row.vs, row.ps, row.perm)
            check(unique not in seen, 'duplicate PSO')
            seen.add(unique)
            check(known.get(row.vs, (-1,))[0] == 0 and known.get(row.ps, (-1,))[0] == 3,
                  'invalid stage link')
            if row.vs not in catalog or row.ps not in catalog:
                excluded.append('missing program')
                continue
            if row.depth and not profile.depth:
                excluded.append('unknown depth')
                continue
            dsv = {24: 45, 32: 20}[profile.depth] if row.depth else 0
            draws.append((row, catalog[row.vs][1], catalog[row.ps][1], dsv))
    check(len(compute)+len(draws) <= limit, 'candidate limit')
    return Plan(compute, tuple(sorted(draws, key=lambda x: (x[0].vs, x[0].ps, x[0].perm))),
                tuple(excluded))


def compute_record(root, cs):
    # Opaque lookup IDs are never G/C blob references.
    body, data = b'', b''
    for b in (root, cs):
        k = sha1(b).digest()
        body += k
        data += pack('<cI', b'B', 20+len(b)) + k + b
    return data + pack('<cI', b'C', 48) + body + bytes(8)


def emit(plan, roots):
    check(plan.compute or plan.draws, 'nothing ready')
    check(set(roots) == set(plan.roots()) and all(roots.values()), 'unresolved root')
    records = [compute_record(roots[(cs,)], cs) for _, cs in plan.compute]
    for row, vs, ps, dsv in plan.draws:
        records.append(graphics(row, dsv, roots[vs, ps], vs, ps))
    check(sum(len(x)+4 for x in records)+4 <= LIMIT, 'wire budget')
    return pack('<I', len(records)) + b''.join(pack('<I', len(x))+x for x in records)
