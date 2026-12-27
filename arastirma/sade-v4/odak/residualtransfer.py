"""Retain the original 2,304-case bank for matched regressions."""
from pathlib import Path
import runpy,sys,json,tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import echotransfer as et
if __name__!='__main__':new=runpy.run_path(str(D/'residualmodel.py'))
def pic(x,p,q,n,m,*,slot,past,age,gap,mv,second,field):
    s=et.transfer.shield(x,p,q,n,m,slot=slot,past=past,age=age,gap=gap,mv=mv,second=second)['shield']
    a=et.arc['pic'](x,p,q,slot=slot,gap=gap)['arc']
    return dict(shield=s,arc=a,**new['pic'](x,p,q,slot=slot,past=past,age=age,gap=gap))
def run():
    e=D/'evidence'
    old=json.loads((e/'transfer.json').read_text())
    path=D.parent/'izlek/unseen.py'
    assert et.sha(path)==et.transfer.SOURCE
    with tempfile.TemporaryDirectory() as folder:
        record=Path(folder)/'test.json'
        args=sys.argv
        try:
            sys.argv=[str(path),'--root',str(D.parent),'--candidate',__file__,'--out',str(record)]
            runpy.run_path(str(path),run_name='__main__')
        finally:sys.argv=args
        data=json.loads(record.read_text())
    assert data['bank']==old['bank'] and data['names']==['V3','shield','arc','flux','orient','split','equal']
    assert data['transitions_per_mode']==old['transitions_per_mode']
    data['matched']=sum(et.check(data[k],old[k])for k in ['normal','isolated'])
    assert data['matched']==3578
    paths=['residualtransfer.py','residualmodel.py','echomodel.py','mixmodel.py',
           'evidence/weights.json','evidence/gradweights.json','evidence/residualweights.json']
    data['inputs']={p:et.sha(D/p)for p in paths}
    (e/'transfer_residual.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run()
