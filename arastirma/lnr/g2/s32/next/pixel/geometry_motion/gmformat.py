"""Dependency-free model identity for the isolated research client."""
import hashlib, math, re, struct

HEADER=struct.Struct('<4s11I')
def parse(data,name):
    if not re.fullmatch('[a-zA-Z0-9_.-]{1,40}',name) or len(data)<48:
        raise ValueError('LGM1 label or size')
    magic,v,w,n,check,space,rec,inputs,flags,precision,radius,hidden=HEADER.unpack_from(data)
    if (magic,v,w,space,rec,inputs,precision)!=(b'LGM1',31,24,1,709,24,32):
        raise ValueError('LGM1 format')
    if (hidden not in (8,12,16,24,32) or radius not in (0,30,60,90,180)
        or flags>=256 or n!=1502+25*hidden+4*(hidden+1) or len(data)!=48+4*n):
        raise ValueError('LGM1 shape')
    h=2166136261
    for b in data[48:]:
        h=((h^b)*16777619)&0xffffffff
    if h!=check or any(not math.isfinite(x) or abs(x)>8 for x, in struct.iter_unpack('<f',data[48:])):
        raise ValueError('LGM1 weights')
    return dict(name=name,sha256=hashlib.sha256(data).hexdigest(),format='LGM1',version=v,width=w,
                params=n,layout='OI f32le',color='linear Rec.709 RGB, pre-HUD',history=bool(flags&4),
                precision='FP32',fg=False,toggle='F3',default_on=False,flags=flags,radius=radius,hidden=hidden)

def checked(root,meta):
    spec=meta['candidate']
    if spec!=parse((root/'selected.lnr').read_bytes(),spec['name']):
        raise ValueError('wrong LGM1 model')
    pin=(root/'game/pin.h').read_bytes()
    if (hashlib.sha256(pin).hexdigest()!=meta['pin'] or spec['sha256'].encode() not in pin or
            ('lnr_label="'+spec['name']+'"').encode() not in pin):
        raise ValueError('LGM1 pin')
    return pin
