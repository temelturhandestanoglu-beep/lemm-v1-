"""Portable LNP1. One P20 readout and one copy of its shared LNG3 trunk."""
import hashlib,struct,json,tempfile,math
from pathlib import Path
import numpy as np
from . import learn
from pnet import HERE,decode,encode
from integrity import must
ROOT=HERE/'wide'
HEAD=struct.Struct('<4s6I32s')
def pack(body,params):
    must(len(params)==5 and all(math.isfinite(x) for x in params),'invalid gate')
    m=decode(body)
    must(m.version==20 and m.w==24 and encode(m)==body,'wide trunk')
    payload=body+struct.pack('<5f',*params)
    return HEAD.pack(b'LNP1',1,3,709,32,len(body),5,hashlib.sha256(payload).digest())+payload
def unpack(blob):
    must(len(blob)>=HEAD.size,'truncated')
    magic,i,j,color,precision,n,k,h=HEAD.unpack_from(blob)
    data=blob[HEAD.size:]
    must((magic,i,j,color,precision,k)==(b'LNP1',1,3,709,32,5) and len(data)==n+20 and
          hashlib.sha256(data).digest()==h,'invalid P20')
    a=struct.unpack_from('<5f',data,n)
    must(pack(data[:n],a)==blob,'model')
    return data[:n],a
def infer(blob,x):
    body,a=unpack(blob)
    if x.ndim==3:return infer(blob,x[None])[0]
    if x.ndim!=4 or x.shape[-1]!=3 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:
        raise ValueError('linear Rec.709')
    m=decode(body)
    # Full-frame prediction, boundaries clamped once at the outer image.
    return np.concatenate([learn.predict(m,x[j:j+1],a) for j in range(len(x))])
def sources(blob):
    from . import p20_engine
    body,a=unpack(blob)
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'p20.lnr'
        p.write_bytes(body)
        return p20_engine.generate(p,'p20',a,False)
def target():
    return pack(learn.P17.read_bytes(),json.loads((ROOT/'gate.json').read_bytes())['weights'])
if __name__=='__main__':
    b=target()
    with (ROOT/'p20.lnp').open('xb') as f:f.write(b)
    print(hashlib.sha256(b).hexdigest(),len(b))
