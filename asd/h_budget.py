"""Pure lab policy for a fixed 6 + 2 fixture. No route, index or file access."""
from hashlib import sha256
from struct import pack

from f_select import materialize,require

POLICIES=('flat160','hint160','flip160','flat184','hint184')
ROUTES=('paired','reuse-in','reuse-out','reuse-free')


def allocate(base,allowed,labels,mode):
    """Probe budget choices. Group membership is an extra synthetic input."""
    require(mode in POLICIES and len(base)==96,'H policy')
    v0={v for v,p,s in base}
    p0={p for v,p,s in base}
    vertices={v for v,p in allowed}
    pixels={p for v,p in allowed}
    require(len(vertices)==len(pixels)==8 and len(allowed)==64 and
            len(v0)==len(p0)==6 and all((v,p) in allowed for v,p,s in base),'H pairing domain')
    extra=vertices-v0
    novel=pixels-p0
    if not mode.startswith('flat'):
        require(set(labels)==extra|pixels and all(x in (0,1) for x in labels.values()),'H synthetic groups')
        for group in (extra,p0,novel):
            require(sum(labels[k] for k in group)==len(group)//2,'unbalanced groups')
    result=set(base)
    for v in sorted(extra):
        for p in sorted(pixels):
            if mode.endswith('184') and p in novel:
                n=16
            else:
                n=4 if mode.endswith('160') else 2
                if not mode.startswith('flat'):
                    same=labels[v]==labels[p]
                    if mode.startswith('flip'):
                        same=not same
                    n += (n//2) if same else -(n//2)
            # Same stable ranking per pair as G, only quota changes.
            states=sorted(range(16),key=lambda i:sha256(b'G1'+v+p+bytes([i])).digest())
            result.update((v,p,s) for s in states[:n])
    require(len(result)==int(mode[-3:]) and base<result,'H count')
    return result


def pack_batch(candidates,catalog):
    require(len(candidates)<=192,'H bound')
    raw=set()
    batch=bytearray(pack('<I',len(candidates)))
    for k in sorted(candidates):
        record=materialize(k,catalog)
        require(len(batch)+4+len(record)<=16*1024*1024,'H byte limit')
        raw.add(record[-764:])
        batch+=pack('<I',len(record))+record
    require(len(raw)==len(candidates),'H duplicate')
    return bytes(batch),raw
