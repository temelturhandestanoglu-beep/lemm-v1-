"""Exercise a real, full 1200-step resume and a damaged checkpoint in isolation."""
import json,torch,tempfile
import ptrain,advanced,pbank
from ptrain import WORK,tag,train
def exercise():
    cfg=next(advanced.trials())
    src=WORK/'runs/p07'
    clean=json.loads((src/'training.json').read_bytes())
    if clean['start']!=0:raise ValueError('expected uninterrupted reference')
    data,meta=pbank.bank()
    with tempfile.TemporaryDirectory(dir=WORK) as name:
        path=WORK/name
        stopped=ptrain.fit(cfg,data,meta,path,400)
        assert stopped['step']==400
        (path/'step00900.json.partial').write_bytes(b'{')
        identity=ptrain.recipe(cfg,meta)[1]
        first,_=ptrain.restore(path,identity)
        assert first['step']==400
        changed=False
        try:ptrain.restore(path,dict(identity,data='changed'))
        except ValueError:changed=True
        assert changed
        evil=path/'step00800.json'
        train.record(evil,dict(task=ptrain.key(identity),step=800,sha='0'*64))
        evil.with_suffix('.pt').write_bytes(b'partial')
        result=ptrain.fit(cfg,data,meta,path)
        info=json.loads((path/'training.json').read_bytes())
        assert info['start']==400 and info['rejected']==[evil.name]
        for k in ('sha256','task','log','order','grads','steps'):assert clean[k]==info[k],k
        return dict(result=result,steps=clean['steps'],order=clean['order'],uninterrupted=clean['sha256'],
                 changed_data_rejected=changed,damaged=info['rejected'],half_write_ignored=True,match=True)
if __name__=='__main__':
    with ptrain.exclusive():
        result=exercise()
        train.record(WORK/'recovery.json',result)
        print(result)
