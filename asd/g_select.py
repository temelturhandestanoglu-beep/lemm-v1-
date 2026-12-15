"""Exhaust a small pool of UNPAIRED synthetic stages, without teacher metadata."""
from hashlib import sha256
from struct import pack

from ue28 import parse
from f_select import choose,library,materialize,require


def options(supplied,catalog,allowed,budget,cap=4):
    """Reject unknown stages, avoid unbounded pairing. No stage-order hints."""
    require(0<len(supplied)<=96 and type(budget) is int and 96<=budget<=160,'G limits')
    require(type(cap) is int and 0<=cap<=4,'G pair limit')
    paired={(vs,ps) for vs,ps,_ in supplied}
    require(len(paired)==6 and paired<=allowed,'G fixture requires six compatible pairs')
    observed={key for pair in paired for key in pair}
    vertex={k for k,item in catalog.items() if item[0]=='vs' and k not in observed}
    pixel={k for k,item in catalog.items() if item[0]=='ps' and k not in observed}
    # Bounds are enforced before constructing the Cartesian product. Partial
    # support keeps the original set instead of pairing an arbitrary prefix.
    if not vertex or not pixel or len(vertex)*len(pixel)>cap:
        return [],'pair-limit'
    possible=[]
    for vs in sorted(vertex):
        for ps in sorted(pixel):
            if not catalog[vs][2] or catalog[vs][2]!=catalog[ps][2] or (vs,ps) not in allowed:
                continue
            possible.append((vs,ps))
    if not possible:
        return [],'no-compatible-pair'
    # Use complete rounds only. Rank without peeking at a reference or using
    # shader file names. No assumption that nearby settings apply to new pairs.
    n=min(16,(budget-96)//len(possible))
    selected=[]
    for v,p in possible:
        states=sorted(range(16),key=lambda i:sha256(b'G1'+v+p+bytes([i])).digest())
        selected.extend((v,p,state) for state in states[:n])
    return selected,'expanded' if n else 'no-round'


def local(cache,entries,identity,allowed,budget,cap=4):
    require(len(cache)<=74+527*128,'cache bound')
    catalog,_=library(entries,identity)
    records=parse(cache)
    exact={(r.vs,r.ps,r.perm) for r in records}
    require(len(exact)==len(records),'G duplicate')
    base=choose(exact,(),96)
    more,reason=options(exact,catalog,allowed,budget,cap)
    selected=base|set(more)
    require(len(base)==96 and len(selected)==96+len(more)<=budget,'G effective budget')
    batch=bytearray(pack('<I',len(selected)))
    raw=set()
    for k in sorted(selected):
        record=materialize(k,catalog)
        require(len(batch)+4+len(record)<=16*1024*1024,'G bytes')
        raw.add(record[-764:])
        batch+=pack('<I',len(record))+record
    require(len(raw)==len(selected),'G duplicate bytes')
    return bytes(batch),raw,reason
