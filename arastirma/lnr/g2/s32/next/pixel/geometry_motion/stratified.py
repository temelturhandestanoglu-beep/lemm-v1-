"""Keep budget for physical stimuli. A nested subset stratified by map, tick and lighting."""
import torch,numpy as np
import gmtrain as t,gmbank,gmnet as g
from stride.p17d3 import isolate
import dual

def balanced(primary,per_frame):
    base=len(primary[0]['f'])
    data,meta=dual.augment(primary)
    if per_frame not in (256,512,1024):raise ValueError('quota')
    # The original capture is already a draw of 2,048 disjoint pixels per tick.
    ids=base+torch.arange(24)[:,None]*2048+torch.arange(per_frame)
    ids=torch.cat([torch.arange(base),ids.reshape(-1)])
    if len(ids.unique())!=len(ids) or max(ids)>=len(data['f']):raise ValueError('sampling error')
    record=dict(parent=meta['sha'],code=g.sha(__file__),quota=per_frame)
    return {k:v[ids] for k,v in data.items()},dict(meta,sha=t.key(record),source=dict(meta['source'],quota=record))

def objective(m,s,c,log=False):
    terms=dual.objective(m,s,c,log)
    # Relative interior of the correctable segment. Control only the excess MAE,
    # preserving gradients for real improvements inside the same mini-batch.
    if c['worst']:
        for key in ('normal','one'):
            if key not in terms:continue
            v=terms[key][2]
            largest=v.topk(max(1,len(v)//4)).values
            terms[key+'_upper']=(c['worst'],largest.mean(),largest)
    return terms

def trial(name,quota,weight,worst):
    engine=isolate(t)
    engine.run=objective
    data=balanced(gmbank.bank('train'),quota)
    c=t.config(name,flags=135,body=.001,stone=1.,metal=.85,hidden=24,start=len(data[1]['families']),
               weight=weight,worst=worst)
    row=engine.fit(c,data,gmbank.bank('dev'))
    print(name,t.summary(row),flush=True)
    return row

def experiments():
    # D38 is the matched unstratified reference. Test identical weights and
    # objective on a lower game fraction before penalizing upper-quartile excess.
    yield trial('D40',256,3.,0.)
    yield trial('D41',256,3.,1.)
    yield trial('D42',512,3.,1.)

if __name__=='__main__':list(experiments())
