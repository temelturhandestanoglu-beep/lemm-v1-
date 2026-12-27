"""Resume separate scene replays. Fixed powers, switch replays and V4 stay separate."""
from pathlib import Path
import argparse
import filecmp
import numpy as np
import graph as g
import scene_score as sc

def methods(power,extra):
    g.require(power in (*g.POWERS,'switch'),'unknown strength')
    g.require(len(set(extra))==len(extra) and 'v3' not in extra,'repeated candidate')
    for key in extra:
        if key in g.EXTRA:g.require(g.EXTRA[key]['strength']==power,'fixed research shader')
        else:g.require(power=='3' and key in g.build.PAIRS,'use existing V4 only at 3')
    return ['v3',*extra]

def trials(group):
    g.require(group in ('S0','S1'),'scene group')
    return ('first','second') if group=='S0' else ('s1first','s1second')

def align(a,b):
    def strip(rec):return {k:v for k,v in rec.items() if k!='log_sha256'}
    g.require(strip(a)==strip(b),'different captures, settings or counters')

def transition(actual,fixed):
    g.require(set(fixed)==set(g.SWITCH) and all(z.shape==actual.shape for z in fixed.values()),'all fixed counterparts required')
    g.require(actual.shape[:2]==(3,10) and actual.shape[-1]==3,'clip sizes')
    result=[]
    for i,name in enumerate(sc.scenes.NAMES):
        for t,power in enumerate(g.SWITCH):
            before=g.SWITCH[t-1] if t else None
            delta=actual[i,t].astype('i4')-fixed[power][i,t].astype('i4')
            rgb=np.abs(delta)
            y,x,c=map(int,np.unravel_index(rgb.argmax(),rgb.shape))
            result.append(dict(scene=name,t=t,power=power,previous=before,peak=int(rgb.max()),
                               where=[x,y,c] if rgb.max() else None,changed=int(rgb.any(-1).sum()),
                               absolute=int(rgb.sum()),squared=int((delta**2).sum()),
                               brightness_bias=float(delta.mean()),pixels=rgb.shape[0]*rgb.shape[1]))
    return result

def get(lab,model,power,group,method,execute):
    prefix='' if power=='3' else 'p'+power+'-'
    wd=lab/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    records=[];paths=[]
    for trial in trials(group):
        path=wd/(prefix+model+'-'+method+'-'+trial)
        verify=not execute or path.exists()
        if verify:g.require((path/'record.json').is_file(),'missing or partial run '+str(path))
        records.append(g.run(lab,model,method,group,trial,30,verify,power))
        paths.append(path/'colour.rgba')
    align(*records)
    g.require(not paths[0].samefile(paths[1]) and filecmp.cmp(*paths,shallow=False),'unmatched buffers')
    return paths[0],records

def produce(lab,model,power,group,extra,execute):
    names=methods(power,extra)
    rec={};paths=[]
    for method in names:
        path,rec[method]=get(lab,model,power,group,method,execute)
        paths.append(('V3' if method=='v3' else method,path))
    result=dict(model=model,power=power,group=group,records=rec,
                inputs_sha256=g.build.sha(lab/'scenehost41'/(group+'.raw')))
    if power=='switch':
        fixed={}
        for p in sorted(set(g.SWITCH)):
            path,rec['fixed'+p]=get(lab,model,p,group,'v3',False)
            fixed[p]=sc.rgba(path)[0]
        result['transition']=transition(sc.rgba(paths[0][1])[0],fixed)
    if extra:
        result['score']=sc.score(group,lab/'scenes/output'/(group+'.npz'),paths)
        for label,path in paths:
            method=label.lower()
            g.require(rec[method][0]['rgba_sha256']==result['score']['methods'][label]['sha256'],'score mismatch')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('power',choices=(*g.POWERS,'switch'))
    p.add_argument('group',choices=('S0','S1'))
    p.add_argument('extra',nargs='*')
    p.add_argument('--execute',action='store_true')
    args=p.parse_args()
    report=produce(args.lab.resolve(),args.model,args.power,args.group,args.extra,args.execute)
    name='-'.join([args.model,args.power,args.group,'v3',*args.extra])
    g.w.save(g.EVIDENCE/'real'/(name+'.json'),report)
