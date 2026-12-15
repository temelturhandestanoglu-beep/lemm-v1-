"""Research only. Candidate selection takes no paths, reference routes, or seeds."""
from collections import defaultdict
from hashlib import sha1, sha256
from struct import pack

import f_recipe
from ue28 import Row, parse
from ue_translate import graphics


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def library(entries, identity):
    """Unordered, local, synthetic-only catalog. A build pins the actual bytes."""
    require(type(identity) is bytes and len(identity)==32,'identity')
    items, stamps = {}, []
    for stage,code,root in entries:
        require(stage in ('vs','ps') and 0<len(code)<=1048576 and 0<len(root)<=65536,'blob')
        require(len(items)<64,'catalog size')
        k=sha1(code).digest()
        require(k not in items,'duplicate or ambiguous shader')
        items[k]=(stage,code,root)
        stamps.append(stage.encode('ascii')+sha256(code).digest()+sha256(root).digest())
    require(items,'empty catalog')
    return items,sha256(b'F1/SM6/D24/triangles/'+identity+b''.join(sorted(stamps))).digest()


def order(exact):
    """Unobserved stage pairings cannot be inferred. Stay within witnessed pairs.

    Round robin across pairs. Within a pair prefer a one-bit change and then
    combinations close to several known states. Ties use opaque digests.
    No calibration on the test schedules.
    """
    by_pair=defaultdict(set)
    for vs,ps,v in exact:
        require(0<=v<16,'bad variant')
        by_pair[vs,ps].add(v)
    choices=[]
    for (vs,ps),states in by_pair.items():
        rank=[]
        for v in range(16):
            if v in states:
                continue
            distances=[(v^seen).bit_count() for seen in states]
            tie=sha256(vs+ps+bytes([v])).digest()
            rank.append((min(distances),sum(distances),tie,v))
        for turn,(d,s,tie,v) in enumerate(sorted(rank)):
            choices.append((turn,d,tie,vs,ps,v))
    return [(vs,ps,v) for _,_,_,vs,ps,v in sorted(choices)]


def choose(source,additional,limit):
    require(type(limit) is int and 1<=limit<=128,'outside candidate budget')
    exact=set(source)|set(additional)
    require(0<len(exact)<=limit,'exact records exceed budget or no data')
    return exact | set(order(exact)[:limit-len(exact)])


def protected(source,additional,base_limit,limit):
    """Optional data must not displace a single baseline candidate.
    Add only witnessed states for previously unseen pairs. If they do
    not fit as a group, fall back to the original selection unchanged.
    """
    require(type(limit) is int and base_limit<=limit<=128,'invalid reserve')
    base=choose(source,(),base_limit)
    known={(v,p) for v,p,_ in base}
    novel={k for k in additional if k[:2] not in known}
    return base|novel if len(base|novel)<=limit else base


def row_for(key):
    vs,ps,v=key
    return Row(0,vs,ps,10 if v&1 else 37,4 if v&2 else 1,bool(v&4),bool(v&8))


def materialize(key,catalog):
    vs,ps,v=key
    require(vs in catalog and ps in catalog and 0<=v<16,'unresolved stage')
    kind,vertex,root=catalog[vs]
    other,pixel,rs=catalog[ps]
    require(kind=='vs' and other=='ps' and root==rs and root,'stage or root mismatch')
    require(sha1(vertex).digest()==vs and sha1(pixel).digest()==ps,'changed stage')
    data=graphics(row_for(key),45 if v&8 else 0,root,vertex,pixel)
    require(data[-769:-764]==pack('<cI',b'G',764),'unexpected raw record size')
    return data


def plan(cache,entries,identity,limit,profile=None,approved=None,reserve_from=None):
    """Trusted inputs are test fixtures. approved is an out-of-band digest,
    not a signature, online trust system, or a production update protocol.
    """
    require(cache is None or len(cache)<=74+527*128,'cache bounds')
    catalog,build=library(entries,identity)
    rows=[] if cache is None else parse(cache)
    fixed={(r.vs,r.ps,r.perm) for r in rows}
    require(len(rows)==len(fixed),'duplicate cache row')
    extra={}
    if profile is not None:
        require(approved is not None and sha256(profile).digest()==approved,'unapproved profile')
        extra=f_recipe.load(profile,build,catalog,limit)
    else:
        require(approved is None,'profile missing')
    both=(choose(fixed,extra,limit) if reserve_from is None
          else protected(fixed,extra,reserve_from,limit))
    output=bytearray(pack('<I',len(both)))
    witnesses={}
    for key in sorted(both):
        data=materialize(key,catalog)
        if key in extra:
            require(data[-764:]==extra[key],'profile changed during materialization')
        require(len(output)+len(data)+4<=16*1024*1024,'batch byte limit')
        output+=pack('<I',len(data))+data
        witnesses[key]=data[-764:]
    return bytes(output),witnesses
