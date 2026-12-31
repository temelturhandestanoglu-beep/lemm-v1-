"""Controlled objective, scale and cross-light interventions."""
from ptrain import config,fit,exclusive,key,recipe,tag,WORK
import pbank,json

def trials():
    for n,x,h in (('p07','','equal'),('p07g','g','equal'),('p07m','m','equal'),('p07k','k','equal'),
                  ('p07h','','hard'),('p07t','mgk','hard')):
        yield config(n,'Long budget, gradient/motion/safety '+x+' '+h,version=20,steps=1200,helps='abcs',extra=x,weight=h)
    for n,c in [('p08',24),('p08n',12),('p08c',6)]:
        yield config(n,'Split gates and free, input width '+str(c),version=21,steps=1200,helps='abcs',cols=c)

def step(cfg,data,meta):
    folder=WORK/'runs'/cfg['name']
    m,ident=recipe(cfg,meta)
    if (folder/'training.json').exists():
        log=json.loads((folder/'training.json').read_bytes())
        if log['task']!=key(ident) or log['sha256']!=tag(folder/'model.lnr'):raise ValueError('identity')
        return None
    return fit(cfg,data,meta,folder)
if __name__=='__main__':
    with exclusive():
        data,meta=pbank.bank()
        for cfg in trials():print(step(cfg,data,meta),flush=True)
