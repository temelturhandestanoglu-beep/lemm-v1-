"""One network, disjoint geometry-checked training pairs. Compare two targets on each single X."""
import json,torch,sys
import numpy as np
import gmnet as g,gmbank,gmtrain as t
from stride.p17d3 import isolate
from two_lamps import ROOT,lab,required
import masked,two_lamps

def augment(primary):
    data,meta=primary
    rows=[]
    refs=[]
    for j in range(8):
        desc=json.loads((ROOT/f'{j}.json').read_bytes())
        path=ROOT/f'{j}.npz'
        required(desc['both']==(j>=4) and desc['level']==lab.LEVELS[j%4] and
                 desc['digest']==g.sha(path) and len(desc['rows'])==3 and
                 all(r['support']>=64 for r in desc['rows']),'geometry replay mismatch')
        with np.load(path,allow_pickle=False) as npz:x=npz['samples']
        required(x.shape==(6144,45) and np.isfinite(x).all(),'incomplete or corrupt')
        equal=np.array_equal(x[:,39:42],x[:,42:45])
        required(equal==desc['both'],'inconsistent lamp redraw')
        rows.append(torch.from_numpy(x))
        refs.append(dict(level=desc['level'],both=desc['both'],package=desc['package'],sha=desc['digest'],
            source=g.sha(ROOT/f'{j}.json'),valid=[r['support'] for r in desc['rows']]))
    required(len({r['package'] for r in refs})==1,'mixed executors')
    block=torch.cat(rows)
    new={k:v.new_zeros((len(block),*v.shape[1:])) for k,v in data.items()}
    new['f'][:,:39]=new['twin'][:,:39]=block[:,:39]
    new['t']=new['t0']=block[:,39:42]
    new['family']=torch.arange(8).repeat_interleave(6144).float()+len(meta['families'])
    new['limits'].fill_(1.)
    total={k:torch.cat([v,new[k]]) for k,v in data.items()}
    total['local']=torch.cat([data['t'],block[:,42:45]])
    sig=dict(base=meta['sha'],pairs=refs,collector=g.sha(two_lamps.__file__),
             code=g.sha(__file__),adapter=g.sha(masked.__file__))
    return total,dict(meta,sha=t.key(sig),source=dict(meta['source'],matched=sig))

def objective(m,s,c,log=False):
    terms=t.run(m,s,c,log)
    # Target and family do not enter m.delta. The separate loss is linear-light
    # MAE in excess of the unmodified input, averaged inside each condition.
    for name,left in [('one',0),('normal',4)]:
        selected=s['family']-c['start']
        ids=(selected>=left)&(selected<left+4)
        if not ids.any():continue
        f,u=t.prepare(s['f'][ids],c)
        x=f[...,:3]
        y=(x+m.delta(f,u)).clamp(0,1)
        ref=s['local'][ids]
        loss=((y-ref).abs().mean(-1)-(x-ref).abs().mean(-1)-.0003).relu()
        terms[name]=(c['weight'],loss.mean(),loss)
        if name=='one':
            target=s['t'][ids]
            excess=((y-target).abs().mean(-1)-(x-target).abs().mean(-1))
            penalty=excess.relu()
            terms['full']=(.5,penalty.mean(),penalty)
    return terms

def experiment():
    training=augment(gmbank.bank('train'))
    dev=gmbank.bank('dev')
    start=len(training[1]['families'])
    trainer=isolate(t)
    trainer.run=objective
    for name,w,tail in [('D37',1.5,0.),('D38',3.,0.),('D39',3.,.25)]:
        c=t.config(name,flags=135,body=.001,stone=1.,metal=.85,hidden=24,start=start,weight=w,tail=tail)
        r=trainer.fit(c,training,dev)
        print(name,t.summary(r),flush=True)
        yield r

if __name__=='__main__':list(experiment())
