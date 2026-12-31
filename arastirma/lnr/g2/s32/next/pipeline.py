"""A finite ordered queue. One writer, durable checkpoints and content-based invalidation."""
import json
from pathlib import Path
import torch
import intervention as it
from train import digest,record

def jobs():
    for seed in (947,2027):
        for name in it.JOBS:
            yield name,seed

def checked(home,stamp):
    receipt=home/'finished.json'
    if not receipt.is_file():return False
    state=json.loads(receipt.read_bytes())
    if state['stamp']!=stamp:raise ValueError('recipe changed')
    verify={k:digest((home/k).read_bytes()) for k in ('result.json','model.lnr','dev.json','resume.json')}
    if state['outputs']!=verify:raise ValueError('finished job was modified')
    cfg=json.loads((home/'result.json').read_bytes())
    if cfg['sha256']!=verify['model.lnr']:raise ValueError('weight digest')
    return True

def advance(work,queue=None,steps=800,stop=None):
    work.mkdir(parents=True,exist_ok=True)
    data=it.bank(work)
    sig=json.loads((work/'data.json').read_bytes())
    completed=[]
    for name,seed in jobs() if queue is None else queue:
        label=f'{name}-{seed}'
        dest=work/label
        stamp=dict(**sig,steps=steps,seed=seed,name=name,torch=str(torch.__version__),
                   driver=digest(Path(__file__).read_bytes()))
        if checked(dest,stamp):
            completed.append(label)
            continue
        result=it.fit(data,dest,name,steps,stop,seed)
        if result is None:return dict(status='paused',job=label,step=stop)
        scores=it.assess(dest/'model.lnr')
        record(dest/'dev.json',scores)
        info={k:{'gain':v['cue']['summary']['all']['gain'],'false':v['decoy']['summary']['all']['false_response']}
              for k,v in scores.items()}
        receipt=dict(stamp=stamp,outputs={k:digest((dest/k).read_bytes()) for k in
                     ('result.json','model.lnr','dev.json','resume.json')},dev=info)
        record(dest/'finished.json',receipt)
        checked(dest,stamp)
        return dict(status='measured',job=label,completed=completed,dev=info,weight=result['sha256'])
    return dict(status='queue exhausted',completed=completed,accepted=False)

def continuity(work):
    # Same real field data, optimizer, RNG, batch order and learning rate schedule.
    data=it.bank(work)
    a=work/'control'
    b=work/'partial'
    full=it.fit(data,a,'r30',steps=60)
    it.fit(data,b,'r30',steps=60,stop=37)
    cut=json.loads((b/'resume.json').read_bytes())
    resumed=it.fit(data,b,'r30',steps=60)
    if full!=resumed or (a/'model.lnr').read_bytes()!=(b/'model.lnr').read_bytes():
        raise ValueError('interrupted training did not reproduce')
    return dict(input=full['config']['data'],stop=cut,final=resumed['sha256'],
                uninterrupted=full['sha256'],identical=full==resumed,steps=60)
