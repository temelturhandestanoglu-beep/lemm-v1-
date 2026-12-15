"""S. Single-file selections from synthetic shader bytes only. No route or pairing hints."""
from collections import Counter
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from f_select import require
from o_select import proposals
from o_signature import embedded

LIMIT = 16*1024*1024
COUNTS = dict(compact=192, wide=192, color=192, basic=384, merged=480,
              samples=576, depth=864, formats=960)


def fields(body):
    require(len(body)==764 and body[496] in (0,1) and body[128] in (0,1),'S layout')
    trailer = unpack_from('<16I',body,700)
    fmt,ds,samples = (trailer[i] for i in (3,11,12))
    require(trailer[:3]==(0,3,1) and fmt in (28,10,24,87,29) and ds in (0,45,20)
            and bool(ds)==bool(body[496]) and samples in (1,4),'S fixed state')
    return body[20:60],fmt,ds,samples,body[128]


def change(items,field,old,new):
    out = {}
    for body,raw in items.items():
        require(raw[-764:]==body and field in (3,11),'S unsupported extension')
        if unpack_from('<I',body,700+4*field)[0]!=old:
            continue
        data = bytearray(raw)
        pack_into('<I',data,len(data)-64+4*field,new)
        key = bytes(data[-764:])
        require(key not in out and key not in items,'S duplicate extension')
        fields(key)
        out[key] = bytes(data)
    require(out,'S empty extension')
    return out


def select(ordinary,extra):
    meta = {body:fields(body) for body in ordinary}
    pairs = sorted({row[0] for row in meta.values()},key=lambda p:(sha256(p).digest(),p))
    require(len(pairs)==24 and all(r[1] in (28,10) for r in meta.values()),'S fixture')
    ten = change(ordinary,3,28,24)
    require({b:x for b,x in ten.items() if fields(b)[3]==1}==extra,'S RT10 cross-check')
    all_samples = ordinary | ten
    # Preserve the original set. Extend one dimension at a time.
    variants = {
        'compact':{b:x for b,x in ordinary.items() if meta[b][0] in pairs[:12]},
        'wide':{b:x for b,x in ordinary.items() if meta[b][3]==1},
        'color':{b:x for b,x in ordinary.items() if meta[b][1]==28 and meta[b][3]==1} | extra,
        'basic':ordinary, 'merged':ordinary|extra, 'samples':all_samples,
        'depth':all_samples|change(all_samples,11,45,20),
        'formats':all_samples|change(ordinary,3,28,87)|change(ordinary,3,28,29),
    }
    for label,group in variants.items():
        by_pair = Counter(fields(b)[0] for b in group)
        size = 12 if label=='compact' else 24
        require(len(group)==COUNTS[label] and len(by_pair)==size and
                set(by_pair.values())=={len(group)//size},('S distribution',label))
        require(all(v[-764:]==k and v[-769:-764]==pack('<cI',b'G',764)
                    for k,v in group.items()),'S record mismatch')
    return variants


def plan(entries):
    roots = {embedded(code):root for stage,code,root in entries}
    require(len(roots)==2,'S root domain')
    _,a,b = proposals(entries)
    _,c,d = proposals(entries,explicit_vs_roots=roots)
    require(a.keys().isdisjoint(c) and b.keys().isdisjoint(d),'S overlapping partitions')
    return select(a|c,b|d)


def packet(label,group):
    require(label in COUNTS and len(group)==COUNTS[label],'S candidate count')
    total = 4+sum(4+len(v) for v in group.values())
    require(total<=LIMIT,'S byte limit')
    out = bytearray(pack('<I',len(group)))
    for body in sorted(group):
        row = group[body]
        require(row[-764:]==body and row[-769:-764]==pack('<cI',b'G',764),'S record boundary')
        out += pack('<I',len(row))+row
    require(len(out)==total,'S packet length')
    return out
