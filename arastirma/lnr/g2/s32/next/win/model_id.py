"""Independent LNG3 parser for the packaged Windows launcher."""
import hashlib
import math
import re
import struct


def parse(data,name):
    if name.lower() in {'s32','g32'} or len(data)<48 or not re.fullmatch('[A-Za-z0-9_.-]{1,40}',name):
        raise ValueError('Short model or invalid label')
    magic,v,w,n,check,*layout=struct.unpack_from('<4s11I',data)
    if magic!=b'LNG3' or v<1 or not w or not n or len(data)!=48+4*n or layout!=[1,709,1,0,32,3,3]:
        raise ValueError('LNG3 layout')
    raw=data[48:]
    h=2166136261
    for b in raw:
        h=((h^b)*16777619)&0xffffffff
    if h!=check or any(not math.isfinite(x) or abs(x)>8 for x, in struct.iter_unpack('<f',raw)):
        raise ValueError('Bad LNG3 payload')
    return dict(name=name,sha256=hashlib.sha256(data).hexdigest(),format='LNG3',version=v,width=w,
                params=n,layout='OIHW f32le',color='linear Rec.709 RGB, pre-HUD',history=False,
                precision='FP32',fg=False,toggle='F3',default_on=False)


def checked(root,meta):
    data=(root/'selected.lnr').read_bytes()
    spec=meta['candidate']
    if spec!=parse(data,spec['name']):
        raise ValueError('Wrong LNG3 model')
    pin=(root/'game/pin.h').read_bytes()
    if (hashlib.sha256(pin).hexdigest()!=meta['pin'] or spec['sha256'].encode() not in pin or
            ('lnr_label="'+spec['name']+'"').encode() not in pin):
        raise ValueError('Compiled pin mismatch')
    return pin
