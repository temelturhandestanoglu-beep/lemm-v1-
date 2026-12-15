"""A small, closed synthetic renderer. No indexes, prior PSOs or reference data."""
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from f_select import library, materialize, require
from o_signature import classify, embedded


def matrix(entries, *, explicit_vs_roots=None):
    """Reject oversized products before trying the first pair."""
    catalog, _ = library(entries, sha256(b'O/SM6/attribute/D24').digest())
    vs, ps = [[k for k in sorted(catalog) if catalog[k][0] == stage] for stage in ('vs', 'ps')]
    require(0 < len(vs)*len(ps) <= 64, 'O pair limit')
    decisions = {(v,p): classify(catalog[v][1], catalog[p][1], explicit_vs_roots=explicit_vs_roots)
                 for v in vs for p in ps}
    return catalog, decisions


def packet(items):
    require(1 <= len(items) <= 192, 'O batch count')
    data = bytearray(pack('<I', len(items)))
    for record in items:
        require(len(data) + 4 + len(record) <= 16*1024*1024, 'O byte limit')
        data += pack('<I', len(record)) + record
    return bytes(data)


def proposals(entries, *, explicit_vs_roots=None):
    """O2 returns only additional pairs. O retains its original strict policy."""
    catalog, decisions = matrix(entries, explicit_vs_roots=explicit_vs_roots)
    if explicit_vs_roots is not None:
        for stage,code,rs in catalog.values():
            require(explicit_vs_roots.get(embedded(code))==rs, 'O2 inconsistent root mapping')
    pairs = sorted((v,p) for (v,p), decision in decisions.items() if decision=='link'
                   and (explicit_vs_roots is None or catalog[v][2]!=catalog[p][2]))
    require(0 < len(pairs)*16 <= 192, 'O state limit')
    ordinary, extra = {}, {}
    for v,p in pairs:
        source = catalog
        if explicit_vs_roots is not None:
            # Only choose the explicit root. Never patch the DXIL or its RTS0.
            kind,pixel,_ = catalog[p]
            source = {**catalog,p:(kind,pixel,catalog[v][2])}
        for state in range(16):
            raw = materialize((v,p,state), source)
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

