"""Cross train-only lamp spectra and azimuths with training shapes."""
import json,os,torch
from unittest.mock import patch
import retrain,pbank,train
from pbank import sha,tag,WORK,HERE

def frames():
    for i in range(16):
        yield 'relit','train-'+str(i),retrain.lighting(i),[4,10,11,12,18,20]

def extra():
    path=WORK/'relit.pt'
    desc=WORK/'relit.json'
    src=dict(pbank.sources(),retrain=tag(HERE.parent/'retrain.py'),relight=tag(HERE/'relight.py'))
    if not desc.exists():
        with patch.object(pbank,'frames',frames):data,rows=pbank.prepare()
        tmp=path.with_suffix('.partial')
        torch.save(data,tmp)
        os.replace(tmp,path)
        train.record(desc,dict(sha256=tag(path),data=sha(data.numpy().tobytes()),source=src,rows=rows))
    info=json.loads(desc.read_bytes())
    if info['source']!=src or info['sha256']!=tag(path):raise ValueError('lighting recipe')
    data=torch.load(path,weights_only=True)
    if sha(data.numpy().tobytes())!=info['data']:raise ValueError('lighting mismatch')
    return data,info

def bank():
    x,m=pbank.bank()
    y,n=extra()
    z=torch.cat([x,y])
    return z,dict(data=sha(z.numpy().tobytes()),source=n['source'])

if __name__=='__main__':
    torch.set_num_threads(1)
    extra()
