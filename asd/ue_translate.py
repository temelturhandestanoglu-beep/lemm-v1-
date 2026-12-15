"""Synthetic v28 subset -> locally materialized, strict B/B/B/G fixtures."""
from hashlib import sha1
from struct import pack
from ue28 import parse


def graphics(row, dsv, root, vs, ps):
    # Win64 raw-record convention (see NOTICE). Materialize B records in memory.
    body = b''
    data = b''
    for blob in (root,vs,ps):
        digest = sha1(blob).digest()
        body += digest
        data += pack('<cI',b'B',20+len(blob)) + digest + blob
    body += bytes(60)
    body += pack('<II',0,0)
    for slot in range(8):
        alpha = slot == 0 and row.alpha
        body += pack('<9IB3x',alpha,0,5 if alpha else 2,6 if alpha else 1,1,2,1,1,4,15)
    # Mask, solid/no culling, depth clipping, no line AA or conservative raster.
    body += pack('<I',0xffffffff)
    body += pack('<IIIiffIIIII',3,1,0,0,0,0,1,row.samples==4,0,0,0)
    body += pack('<IIIIBBxx',row.depth,row.depth,4 if row.depth else 8,0,255,255)
    body += pack('<IIII',1,1,1,8)*2
    if len(body) != 548:
        raise ValueError('G framing')
    # The parser accepted exactly this declaration. Only the renderer's
    # four known attributes may reach this encoder.
    body += pack('<I',4)
    for element in [(0,6,0,0,0,0),(1,16,0,12,0,0),(2,28,1,0,1,1),(3,16,1,4,1,1)]:
        body += pack('<I9s6I',9,b'ATTRIBUTE',*element)
    fmt = {37:28,10:10}[row.fmt]
    body += pack('<16I',0,3,1,fmt,*([0]*7),dsv,row.samples,0,0,0)
    return data + pack('<cI',b'G',len(body)) + body


def translate(cache, catalog, policy, budget):
    """No access to a reference schedule, game, device, or remote lookup.

    catalog maps synthetic FSHAHash to (stage, local DXIL, extracted root).
    File authenticity is outside this in-process, synthetic-only format.
    """
    formats = {'24':(45,), '32':(20,), 'both':(45,20)}
    if policy not in formats or not 0 < budget <= 192 or len(cache)>74+527*128:
        raise ValueError('unsupported policy or input budget')
    planned = []
    seen = set()
    for row in parse(cache):
        def resolve(key, stage):
            item = catalog.get(key)
            if not item or item[0]!=stage or not item[2] or sha1(item[1]).digest()!=key:
                raise ValueError('missing, changed, or wrong stage')
            return item[1:]
        vs, root = resolve(row.vs,'vs')
        ps, other = resolve(row.ps,'ps')
        if root!=other:
            raise ValueError('root mismatch')
        for dsv in formats[policy] if row.depth else (0,):
            k = (row.vs,row.ps,row.fmt,row.samples,row.alpha,dsv)
            if k in seen:
                raise ValueError('duplicate logical pipeline')
            seen.add(k)
            planned.append((row,dsv,root,vs,ps))
            if len(planned)>budget:
                raise ValueError('candidate limit exceeded')
    batch = bytearray(pack('<I',len(planned)))
    for args in planned:
        record = graphics(*args)
        if len(batch)+4+len(record)>16*1024*1024:
            raise ValueError('batch byte limit')
        batch += pack('<I',len(record)) + record
    return bytes(batch),len(planned)
