"""Independent U producer. Synthetic v2 subset, 20-byte opaque handles, no external assets."""
from dataclasses import replace
from hashlib import sha1, sha256
from random import Random
from struct import pack

from u_library import Profile, check, digest, emit, read_library, resolve
from ue_fixture import fixture


def table(entries):
    groups = [[] for _ in range(6)]
    code = bytearray()
    for i, (key, f, blob) in enumerate(entries):
        size = len(blob)
        groups[0].append(sha1(b'synthetic-map'+key).digest())
        groups[1].append(key)
        groups[2].append(pack('<IIII', i, 1, i, 1))
        groups[3].append(pack('<QIIB', len(code), size, size, f))
        groups[4].append(pack('<qq', len(code), size))
        groups[5].append(pack('<I', i))
        code.extend(blob)
    out = bytearray(pack('<I', 2))
    for column in groups:
        out.extend(pack('<i', len(column)))
        out.extend(b''.join(column))
    return bytes(out+code)


def make(programs, seed):
    rng = Random(seed)
    build = digest(b'synthetic-SM6-tier3-d24-'+str(seed).encode())
    tokens = [[rng.randbytes(32) for _ in range(3)] for i in range(16)]
    rows, entries, reference = [], [], {}
    for i, trio in enumerate(tokens):
        # Two known depth states and two that do not use depth per pair.
        for state in rng.sample(range(8), 2)+rng.sample(range(8, 16), 2):
            rows.append((i, state))
        for token, freq, stage in zip(trio, (0, 3, 5), ('vs', 'ps', 'cs')):
            key = sha1(token).digest()
            entries.append((key, freq, programs[i, stage]))
            reference[key] = i if stage != 'cs' else i+16
    rng.shuffle(entries)
    cache, _ = fixture(rows, [pair[:2] for pair in tokens], seed ^ 905)
    inventory = tuple(sorted((key, f, digest(data)) for key, f, data in entries))
    check(len(reference) == len({h for _, _, h in inventory}) == 48, 'fixture collision')
    check(not set(reference) & {sha1(b).digest() for _, _, b in entries}, 'non-opaque ID')
    return Profile(build, digest(cache), inventory, 24), cache, entries, reference, rows


def controls(profile, cache, entries):
    build = profile.build
    raw = table(entries)
    catalog = read_library(raw)
    check(list(catalog.items()) == [(k, (f, b)) for k, f, b in entries], 'reader')
    complete = resolve(profile, build, [raw], cache)
    check(len(complete.draws) == 64 and len(complete.compute) == 16, 'complete')
    check(resolve(profile, build, [table(entries[::-1])], cache) == complete, 'reordering')
    check(resolve(profile, build, [table(entries[::2]), table(entries[1::2])], cache) == complete,
          'split library')
    rejected = []

    def reject(label, expected, action, *args):
        try:
            action(*args)
        except ValueError as e:
            check(str(e) == expected, (label, 'unexpected rejection', str(e)))
            rejected.append(label)
            print('U REJECT', label, str(e))
        else:
            raise ValueError('accepted '+label)

    n = len(entries)
    at = 20 + 56*n   # first code descriptor
    def patch(pos, fmt, val):
        v = pack(fmt, val)
        return raw[:pos]+v+raw[pos+len(v):]

    for label, reason, bad in (
        ('version1', 'v2 only', patch(0, '<I', 1)),
        ('negative', 'array length', patch(4, '<i', -1)),
        ('oversized', 'array length', patch(4, '<i', 2147483647)),
        ('overlap', 'payload span', patch(at+17, '<Q', 0)),
        ('compressed', 'compressed', patch(at+12, '<I', len(entries[0][2])+8)),
        ('index', 'map profile', patch(28+89*n, '<I', n)),
        ('preload', 'payload span', patch(24+73*n, '<q', -1)),
        ('stage', 'stage', patch(at+16, 'B', 0 if entries[0][1] else 3)),
        ('unsupported', 'frequency', patch(at+16, 'B', 2)),
        ('truncated', 'payload bounds', raw[:-1]),
        ('trailing', 'trailing bytes', raw+b'!'),
        ('duplicate', 'ambiguous ID', table(entries+[entries[-1]])),
        ('prefix', 'payload wrapper', table([(entries[0][0], entries[0][1], b'X'+entries[0][2])]))
    ):
        reject(label, reason, read_library, bad)

    g = [e for e in entries if e[1] == 0]
    moved = [(g[0][0], 0, g[1][2]), (g[1][0], 0, g[0][2])]
    reject('same-stage-swap', 'unapproved mapping', resolve, profile, build, [table(moved)], cache)
    reject('stale', 'build', resolve, profile, bytes(32), [raw], cache)
    reject('cache-change', 'cache revision', resolve, profile, build, [raw], cache[:-1])
    reject('cache-short', 'cache revision', resolve, profile, build, [raw], b'')
    reject('overlap-libraries', 'repeated source', resolve, profile, build, [raw, raw], cache)
    reject('budget', 'candidate limit', resolve, profile, build, [raw], cache, 79)
    reject('ambiguous-inventory', 'inventory', resolve,
           replace(profile, inventory=profile.inventory*2), build, [raw], cache)
    reject('bad-depth', 'depth policy', resolve, replace(profile, depth=16), build, [raw], cache)
    reject('absent-roots', 'unresolved root', emit, complete, {})
    for name, lib, data in [('cache-only', [], cache), ('none', [], None),
                            ('graphics-no-cache', [table(g)], None)]:
        plan = resolve(profile, build, lib, data)
        check(not plan.draws and not plan.compute, 'silent guess')
        reject(name, 'nothing ready', emit, plan, {})
    print('U CONTROL rejects='+str(len(rejected)), 'reorder=ok split=ok no_opaque_equals_sha1=48')
    return raw, sha256(b''.join(k+bytes([freq])+digest(blob) for k, freq, blob in entries)).hexdigest()
