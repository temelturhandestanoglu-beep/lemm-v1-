"""Preserve the pinned İzlek recurrence, adding energy to the centre observations."""
from pathlib import Path
import hashlib,json,runpy,sys,tempfile
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path.insert(0,str(D))
import transfer
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if __name__!='__main__':
    model=runpy.run_path(str(D/'echomodel.py'))
    arc=runpy.run_path(str(D/'mixmodel.py'))
def pic(x,p,q,n,m,*,slot,past,age,gap,mv,second,field,energy):
    s=transfer.shield(x,p,q,n,m,slot=slot,past=past,age=age,gap=gap,mv=mv,second=second)['shield']
    a=arc['pic'](x,p,q,slot=slot,gap=gap)['arc']
    return dict(shield=s,arc=a,**model['pic'](x,p,q,slot=slot,past=past,age=age,gap=gap,mv=mv,field=field,energy=energy))

def source(novel):
    text=transfer.upstream('izlek/unseen.py',transfer.SOURCE).decode()
    def patch(a,b):
        nonlocal text
        assert text.count(a)==1
        text=text.replace(a,b)
    patch('        z=np.concatenate([both(img)',"""        energy=np.stack([np.sum(v*v,-1).mean(-1) for v in (delta,isolated)],-1)[...,None]
        assert np.all((field*field).sum(-1,keepdims=True)<=energy+1.e-12)
        z=np.concatenate([both(img)""")
    patch('n,m,second,field,v[j]', 'n,m,second,field,energy,v[j]')
    patch('field,v3=np.split(w.reshape(-1,3,2,25)','field,energy,v3=np.split(w.reshape(-1,3,2,26)')
    patch('15,18,19,22]', '15,18,19,22,23]')
    patch('second=second,field=field)', 'second=second,field=field,energy=energy)')
    if novel:
        patch('SEED=245936','SEED=619804')
        patch('TONES=(7,12,17,22)','TONES=(5,10,16,24)')
        patch('edge=(9,24,58,105)', 'edge=(18,44,92,154)')
        patch("    light_delta=np.array", """    # Independent stresses. Woven, chirped and sparse high-contrast substrates.
    t={'grain':3.1*np.sin(.6*u+v+a)*np.cos(1.6*u-.9*v+b)+1.4*grain,
       'wave':4.2*np.sin(.13*(u*u+v*v)+a)+np.cos(1.7*v+b),
       'tile':np.where((u*3+v*5)%11<2,7.,-1.)+grain}[plan['texture']]
    light_delta=np.array""")
    return text

def check(a,b):
    if isinstance(b,dict):return sum(check(a[k],v) for k,v in b.items())
    if isinstance(b,list):return sum(check(a[i],b[j]) for i,j in enumerate((0,1,13)))
    assert a==b,(a,b)
    return 1

def run(novel):
    original=json.loads((E/'transfer.json').read_text())
    assert original['names'][13]=='arc'
    assert sha(D.parent/'izlek/unseen.py')==transfer.SOURCE
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'with_energy.py'
        path.write_text(source(novel))
        args=sys.argv
        try:
            sys.argv=[str(path),'--root',str(D.parent),'--candidate',__file__,'--out',folder+'/result.json']
            runpy.run_path(str(path),run_name='__main__')
        finally:sys.argv=args
        data=json.loads((Path(folder)/'result.json').read_text())
    assert data['names']==['V3','shield','arc','bridge','chord','slew','lead']
    assert data['original_methods_checked']==['V3','shield']
    assert data['transitions_per_mode']==original['transitions_per_mode']
    assert data['original_verified_per_mode']==192
    assert (original['bank']!=data['bank'])==novel
    for mode in ['normal','isolated']:assert data[mode]['cases']==2304
    if not novel:
        data['matched']=sum(check(data[k],original[k])for k in ['normal','isolated'])
        assert data['matched']==3578
    data['novel']=novel
    paths=['echotransfer.py','echomodel.py','mixmodel.py','evidence/weights.json','evidence/gradweights.json']
    data['inputs']={p:sha(D/p)for p in paths}
    (E/('novel_echo.json' if novel else 'transfer_echo.json')).write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run('--novel' in sys.argv)
