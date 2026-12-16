"""Rebuild seven known states from two SDK records and a sealed renderer recipe.

No discovery of unknown roots or new fixed states. The only CLI input comes
from the lab's own SODB and dc_read.cpp. The caller separately checks the
full descriptor digest, original renderer and adapter-specific receipt.
"""
from hashlib import sha256
from struct import unpack_from

import dc_plan as dc
from dc_plan import need


def restore(data,pins,build):
    need(type(data) is bytes and 0<len(data)<=6*(4+(1<<20)) and len(pins)==4,'input scope')
    pos=0
    def take():
        nonlocal pos
        need(pos+4<=len(data),'short header')
        n,=unpack_from('<I',data,pos)
        pos+=4
        need(36<=n<=1<<20 and pos+n<=len(data),'bad length')
        pos+=n
        return data[pos-n:pos]
    by_hash={}
    for _ in range(2):
        for allowed in ((pins[0],),pins[1:3],(pins[3],)):
            blob=take()
            key=sha256(blob).digest()
            need(key in allowed and by_hash.setdefault(key,blob)==blob,'unknown binding')
    need(pos==len(data) and set(pins)==by_hash.keys(),'missing vertex variant or excess data')
    blobs=tuple(by_hash[key] for key in pins)
    modes=[dc.plan(pins,build,blobs,wire) for wire in (False,True)]
    states=tuple(dict.fromkeys(modes[0]+modes[1]))
    need(len(states)==7,'wrong state count')
    return blobs,states
