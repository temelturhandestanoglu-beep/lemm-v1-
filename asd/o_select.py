"""A small, closed synthetic renderer. No indexes, prior PSOs or reference data."""
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from f_select import library, materialize, require
from o_signature import classify


def matrix(entries):
    """Reject oversized products before trying the first pair."""
    catalog, _ = library(entries, sha256(b'O/SM6/attribute/D24').digest())
    vs, ps = [[k for k in sorted(catalog) if catalog[k][0] == stage] for stage in ('vs', 'ps')]
    require(0 < len(vs)*len(ps) <= 64, 'O pair limit')
    decisions = {(v,p): classify(catalog[v][1], catalog[p][1]) for v in vs for p in ps}
    return catalog, decisions


def packet(items):
    require(1 <= len(items) <= 192, 'O batch count')
    data = bytearray(pack('<I', len(items)))
    for record in items:
        require(len(data) + 4 + len(record) <= 16*1024*1024, 'O byte limit')
        data += pack('<I', len(record)) + record
    return bytes(data)


def proposals(entries):
    """The two lists use declared format and render-state assumptions only."""
    catalog, decisions = matrix(entries)
    pairs = sorted(pair for pair, decision in decisions.items() if decision == 'link')
    require(0 < len(pairs)*16 <= 192, 'O state limit')
    ordinary, extra = {}, {}
    for v,p in pairs:
        for state in range(16):
            raw = materialize((v,p,state), catalog)
            ordinary[raw[-764:]] = raw
            if state & 3:
                continue
            # Separate, opt-in hypothesis for 10-bit UNORM at 1x only.
            # The G trailer starts at -64. Slot zero follows strip, topology and count.
            item = bytearray(raw)
            require(unpack_from('<4I', item, len(item)-64) == (0,3,1,28), 'O RT layout')
            pack_into('<I', item, len(item)-52, 24)  # DXGI_FORMAT_R10G10B10A2_UNORM
            item = bytes(item)
            extra[item[-764:]] = item
    require(len(ordinary)==16*len(pairs) and len(extra)==4*len(pairs)
            and ordinary.keys().isdisjoint(extra), 'O duplicate candidate')
    return decisions, ordinary, extra


def partitions(records):
    """Assign a unique nonzero 8-bit code to each raw descriptor, independent of paths."""
    require(1 <= len(records) <= 192, 'O code domain')
    return {body: i for i,body in enumerate(sorted(records, key=lambda b:(sha256(b).digest(),b)), 1)}


def batches(ordinary, extra):
    tags = partitions(ordinary)
    out = {'full':ordinary, 'extra':extra}
    for bit in range(8):
        out[f'bit{bit}'] = {body:raw for body,raw in ordinary.items() if tags[body] & (1<<bit)}
    return {label:(packet([items[k] for k in sorted(items)]), set(items))
            for label,items in out.items()}

