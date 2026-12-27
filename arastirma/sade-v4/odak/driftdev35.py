"""Review a development replay of Drift. Every control comes from its original trace."""
import argparse
from pathlib import Path
import numpy as np
import driftread32 as a
import driftrerun35 as b
from driftloss35 import residual, energy, SURFACE
from summary import D,sha,read
from audit26 import save

bind,require=b.bind,b.require

def stain(values):
    change = np.diff(values.astype(np.int32),axis=0)
    return np.abs(change[...,[0,2]]-change[...,1:2]).max(-1)

def surfaces(frames,masks,rec):
    energies={m:energy(np.diff(residual(v),axis=0)) for m,v in frames.items()}
    stable=stain(frames['V3'][0])==0
    jumps={m:stable & (stain(v[0])>1) for m,v in frames.items()}
    ref=energies['pinion']
    require(np.all(np.sum([masks[k] for k in SURFACE],axis=0)==1),'surface partition')
    out={}
    for m,v in frames.items():
        e=energies[m]
        require(e.sum(1).tolist()==rec['scores'][m]['all']['movement'],'energy')
        require(int(jumps[m].sum())==rec['regressions'][m]['new']['scene_colour'],'jumps')
        d=e-ref
        table=out[m]={}
        for k in SURFACE:
            j=masks[k]
            q=d[:,j]
            table[k]=dict(n=int(j.sum()),movement=e[:,j].sum(1).tolist(),
                jumps=int(jumps[m][:,j].sum()),stable=int(stable[:,j].sum()),
                new=int((jumps[m][:,j]&~jumps['pinion'][:,j]).sum()),
                gone=int((~jumps[m][:,j]&jumps['pinion'][:,j]).sum()),
                spent=int(q[q>0].sum()),saved=int(-q[q<0].sum()),
                worse=int((q>0).sum()),better=int((q<0).sum()),
                against_V3=int((e[:,j]>energies['V3'][:,j]).sum()),
                clean_changes=int(np.any(v[1][:,j]!=frames['pinion'][1][:,j],axis=-1).sum()))
    return out

def review(doc,spec,old,live):
    names=(*a.SHOW,*doc['live'][1:])
    groups={}
    def blocks(raw,info,design,all_names):
        net=next(n for n in b.R.NETS if info is doc['files'][n])
        cached=(old/(net+'.bin')).read_bytes()
        prior_it=a.read_blocks(cached,doc['cached_files'][net],design,list(b.PRIOR))
        live_it=bind(a.read_blocks,SHOW=tuple(doc['live']))(raw,info,design,doc['live'])
        for (case,p),(k,q) in zip(prior_it,live_it,strict=True):
            require(case==k and np.array_equal(p['V3'],q['V3']),'live V3 changed')
            merged={**p,**q}
            require(tuple(merged)==names and all_names==doc['names'],'show list')
            xyz,masks=a.r.alignment(k,design['cases'][k])
            tag=net+'/'+k
            groups[tag]=surfaces(merged,masks,doc['records'][tag])
            yield k,merged
    pairs=[(None,m) for m in names]+[(ref,m) for j,m in enumerate(names) for ref in names[:j]]
    local=bind(a.base.local,h=a.r,SHOW=names)
    locations=bind(a.base.locations,PAIRS=pairs,local=local)
    trace=bind(a.trace_network,SHOW=names,read_blocks=blocks)
    inspect=bind(a.summary,SHOW=names,locations=locations,trace_network=trace,
                 totals=bind(a.totals,SHOW=names),sensitivity=bind(a.sensitivity,SHOW=names))
    out=inspect(doc,spec,live)
    del out['candidate']
    out.update(purpose='development',live=doc['live'],cached=doc['cached'],surfaces=groups)
    prior=read('drift31_review')
    for group,table in [('overall',out['overall']),*out['by_mode'].items()]:
        oldtab=prior['overall'] if group=='overall' else prior['by_mode'][group]
        for m in a.SHOW:require(table['methods'][m]==oldtab['methods'][m],'control '+group+' '+m)
    return out

def report(root,key):
    old=root/'drift31a'/'run'
    live=root/key/'run'
    pins={k:sha(D/'evidence'/(key+'_'+k+'.json')) for k in ('record','score','methods')}
    for k,h in pins.items():
        b.R.verify(live/(k+'.json') if k!='methods' else live.parent/'methods.json',h)
    doc=read(key+'_score')
    require(doc['record_sha256']==pins['record'] and doc['manifest_sha256']==pins['methods'],'dev pins')
    b.verify(doc,read('drift31_score'))
    out=review(doc,b.scene(),old,live)
    out.update(sha256=pins,source={k:sha(D/k) for k in ('driftdev35.py','driftread32.py',
               'driftloss35.py','driftrerun35.py','test_driftdev35.py')})
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('key',choices=('drift35a','drift36a'))
    args=p.parse_args()
    doc=report(args.root,args.key)
    save(D/'evidence'/(args.key+'_review.json'),doc)
    for k,v in doc['overall']['methods'].items():print(k,v['means'],v['new'],v['loss_cases'])
