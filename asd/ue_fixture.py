"""Generate lab-only v28 buffers and independent draw schedules. No UE SDK."""
from hashlib import sha1
from random import Random
from struct import pack


def schedules():
    fixed = {tag: [(i, v) for i in range(8) for v in range(16)
                   if ((v >> 2) - i - 3 * (v & 3)) % 4 == offset]
             for offset, tag in enumerate('ab')}
    # A separate selection without the four-states-per-pair assumption.
    fixed['r'] = Random(281216).sample([(i,v) for i in range(8) for v in range(16)],48)
    return fixed


def body(vertex, pixel, state):
    rt = [37,10][state % 2]
    msaa, blend, writable = bool(state & 2), bool(state & 4), bool(state & 8)
    g = pack('<I',1) + vertex + pixel + bytes(60)
    g += pack('<I',4)
    g += bytes.fromhex('0000030014000000 000c020114000000 010007020c000100 010402030c000100')
    g += bytes([0,4,5,0,1,0,15] if blend else [0,1,0,0,1,0,15])
    g += bytes(7*7) + pack('<II',0,0)
    g += pack('<ffBBBI',0,0,2,0,0,msaa)
    g += pack('<IB',writable,1 if writable else 7)
    g += pack('<IBBBB',0,7,0,0,0)*2 + bytes([255,255])
    g += pack('<IQBB',rt,0,0,0) + bytes(7*14)
    g += pack('<IIIIQ',1,4 if msaa else 1,0,11 if writable else 0,0)
    g += bytes(7) + pack('<II',0,0)
    if len(g) != 393:
        raise ValueError('body framing')
    return g


def fixture(schedule, pairs, seed):
    rng = Random(seed)
    keys = rng.sample(range(1,2**32),len(schedule))
    shuffled = list(schedule)
    rng.shuffle(shuffled)
    toc = 49 + 393*len(schedule)
    data = bytearray(pack('<QI',0x5049504543414348,28) + bytes(21) + pack('<QQ',toc,0))
    entries = []
    for j,(i,v) in enumerate(shuffled):
        vs, ps = [sha1(s).digest() for s in pairs[i]]
        hashes = vs+ps if j%2 else ps+vs
        entries.append(pack('<IQQ',keys[j],len(data),393) + bytes(52)
                       + pack('<I',2) + hashes + bytes(18))
        data += body(vs,ps,v)
    rng.shuffle(entries)
    data += pack('<QBII',0x544F435354415232,0,0,len(entries))
    data += b''.join(entries) + pack('<Q',0x454F462D4D41524B)
    return bytes(data), shuffled
