"""Train-only one-sided game excess loss. The inference graph stays identical."""
import sys
import torch
import gmtrain as t, gmbank, gmnet as g
import train_live as live
from stride.p17d3 import isolate

def objective(model,batch,c,log=False):
    terms=t.run(model,batch,c,log)
    # Membership is training metadata, never a feature. Never call with dev samples.
    rows=batch['family']>=c['game_start']
    if not rows.any():return terms
    f,u=t.prepare(batch['f'][rows],c)
    target=batch['t'][rows]
    x=f[:,:3]
    y=(x+model.delta(f,u)).clamp(0,1)
    excess=(y-target).abs().mean(-1)-(x-target).abs().mean(-1)
    loss=(excess-.0003).relu()
    terms['normal_excess']=(c['excess'],loss.mean(),loss)
    return terms

def train(name,excess,steps=400,hidden=12,seed=391):
    trainer=isolate(t)
    trainer.run=objective
    tr,dev=map(gmbank.bank,('train','dev'))
    paired=live.game_rows()
    data=live.extend(tr,paired,6144)
    start=len(tr[1]['families'])
    args=t.config(name,flags=135,body=.001,stone=1.,metal=.85,game_start=start,excess=excess,
                  objective=g.sha(__file__),steps=steps,hidden=hidden,seed=seed)
    result=trainer.fit(args,data,dev)
    print(name,t.summary(result),flush=True)
    return result

def experiment():
    for k,w in (('D33a',.25),('D33b',1.),('D33c',3.)):
        yield train(k,w)

if __name__=='__main__':list(experiment())
