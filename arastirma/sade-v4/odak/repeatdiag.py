"""Retain four exact controls and the entire scene and score, change four methods only."""
import json,sys,tempfile
from pathlib import Path
from summary import read,sha,D,E
from series import groups
import diacheck
from diagonal import NAMES
from attribution import replace
NEW=groups['invariant'][1].split()
CURRENT=NAMES[:4]+NEW

def observed():
    assert sha(D/'diagonal.py')=='303f8de50dd5fbf409f50d78414668ade22be37f719559f91624403862afa1ba'
    text=(D/'diagonal.py').read_text()
    text=replace(text,"'joint','radial','collar','rebuild'",','.join(map(repr,NEW)))
    text=replace(text,"('grad','opening')","('grad','opening','invariant')")
    text=replace(text,".get(name,'opening')",".get(name,'invariant')")
    ns=dict(__name__='paired',__file__=str(D/'diagonal.py'))
    exec(compile(text,ns['__file__'],'exec'),ns)
    assert ns['NAMES']==CURRENT
    return ns['run']

def verify(d):
    old=read('diagonal')
    assert d['frames']==old['frames']==1536
    assert d['sources']==old['sources'] and d['repeat']==sha(Path(__file__))
    for net in ['base','alt']:
        assert d['programs'][net]==old['programs'][net]
        for k in map(str,range(4)):
            rows=d['samples'][net][k]
            assert list(rows)==CURRENT
            for name in NAMES[:4]:
                assert rows[name]==old['samples'][net][k][name]
                assert d['programs'][name]==old['programs'][name]
    assert sha(D/'diacheck.py')=='03873f73586b658cde4c3e23289c3b538ac17beee28f2ebc0c9200f2e4f40247'
    code=replace((D/'diacheck.py').read_text(),".get(name,'opening')",".get(name,'invariant')")
    ns=dict(__name__='score',__file__=str(D/'diacheck.py'))
    exec(compile(code,ns['__file__'],'exec'),ns)
    ns.update(NAMES=CURRENT,read=lambda p:d if p=='diagonal' else read(p))
    result=ns['check']()
    base=diacheck.check()
    for n in NAMES[:4]:assert result[n]==base[n]
    return {n:result[n]for n in NEW}

def run(tmp,v3):
    data=observed()(tmp,v3)
    data['repeat']=sha(Path(__file__))
    verify(data)
    (E/'diagonal_invariant.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        with tempfile.TemporaryDirectory()as tmp:run(Path(tmp),Path(sys.argv[1]).resolve())
    for name,row in verify(read('diagonal_invariant')).items():
        print(name,*[k+'=%.5g/%d'%(row[k]['value'],len(row[k]['losses']))for k in
                     ('trail','first','fluctuation','uncovered','stopped','new','v3_stable_peak')])
