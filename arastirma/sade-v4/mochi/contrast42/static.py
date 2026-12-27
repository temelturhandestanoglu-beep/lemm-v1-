"""Fixed wall only. Split mean squared source correction into a fixed vector and temporal variance."""
from pathlib import Path
import argparse,sys,numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import matched, stripe, overview, graph as g, build as b, wavecheck as w
check=w.require
LAB=Path('/workspace/scratch/mochi40')
WAVE=LAB/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
PILOT=D.parent/'treatment42'
METHODS={'1':'chime','2':'aralik','3':'spar'}

def decompose(correction,original):
    check(correction.shape==original.shape and correction.ndim==3 and correction.shape[2]==3,'clip')
    check(correction.dtype==original.dtype==np.int32,'signed code values')
    mean=correction.mean(0)
    ref=original.mean(0)
    total=float(np.square(correction,dtype='f8').mean())
    fixed=float(np.square(mean).mean())
    variable=float(np.square(correction-mean).mean())
    check(abs(total-fixed-variable)<1e-9,'energy identity')
    norm=np.sum(mean*mean,axis=1)
    base=np.sum(ref*ref,axis=1)
    dot=(mean*ref).sum(1)
    check(base.sum()>0,'no reference effect')
    # Separate opponent-space and brightness components without clipping or fitting.
    c=np.stack((mean[:,0]-mean[:,1],mean[:,2]-mean[:,1]),axis=1)
    return dict(points=len(mean),total_rms=float(np.sqrt(total)),constant_rms=float(np.sqrt(fixed)),
        temporal_rms=float(np.sqrt(variable)),constant_chroma_rms=float(np.sqrt(np.square(c).mean())),
        constant_luma_rms=float(np.sqrt(np.square(mean@np.array([.2126,.7152,.0722])).mean())),
        signed_projection_on_v3=float(dot.sum()/base.sum()),stable_opposite=int(np.sum(dot<0)),
        fewer_than_half_length=int(np.sum(4*norm<base)),more_than_twice_length=int(np.sum((norm>4*base)&(base>0))),
        nonzero_v3=int(np.count_nonzero(base)),lost=int(np.sum((norm==0)&(base>0))))

def paired(paths,identity):
    check(len(paths)==len(identity)==2 and not paths[0].samefile(paths[1]),'independence')
    check(identity[0]==identity[1] and all(b.sha(z)==identity[0] for z in paths),'different pixels')
    return stripe.read_rgba(paths[0])[0]

def study(model,power):
    key=METHODS[power]
    item=overview.DATA/f'{model}-{power}-v3-{key}-event.json'
    prior=g.load(item)
    p=PILOT/(model+'-pilot.json')
    pair=g.load(p)
    src,fg=matched.pattern()
    mask=~fg.any(0)
    base=src[:,mask]
    check((base[0]==base).all() and base.shape[0]==8,'not a fixed surface')
    results={}
    def add(label,pixels,target):
        nonlocal ref
        arr=pixels[:,mask].astype('i4')-base
        if label=='v3':ref=arr
        val=decompose(arr,ref)
        check(abs(val['total_rms']-target)<1e-7,'rms not anchored to prior measurements')
        results[label]=val
    ref=None
    for name in ('v3',key):
        trials=(('c' if name=='v3' else 'event'),'repeat') if power=='3' else ('power','powerrep')
        prefix='' if power=='3' else 'p'+power+'-'
        paths=[WAVE/(prefix+model+'-'+name+'-'+t)/'colour.rgba' for t in trials]
        rows=prior['methods'][name]['records']
        overview.check_runs(rows,model,int(power),name,'stripe')
        add(name,paired(paths,[r['rgba_sha256'] for r in rows]),prior['methods'][name]['metrics']['wall_rgb_rms'])
    tag=key+'_stripe'
    captures=[pair[r]['blocks'][tag] for r in ('first','second')]
    check(all(x['power']==power and x['method']==key and x['scene']=='stripe' for x in captures),'pilot binding')
    paths=[LAB/'batch'/('recipient42_'+model+t)/(tag+'.rgba') for t in 'ab']
    first=PILOT/(model+'-first.json')
    doc=g.load(first)
    check(doc['trial']==pair['first'],'old pilot')
    add('recipient',paired(paths,[x['rgba_sha256'] for x in captures]),
        doc['measurements'][power]['versus_v3']['wall_rgb_rms'])
    return dict(model=model,power=int(power),frames=8,results=results,
                pins={k.name:b.sha(k) for k in [p,first,item,Path(__file__),Path(matched.__file__)]})

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    model=p.parse_args().model
    for power in ('3','2','1'):
        row=study(model,power)
        w.save(D/(model+'-'+power+'.json'),row)
        for k,v in row['results'].items():
            print(model,power,k,*[round(v[f],5) for f in ('constant_rms','temporal_rms','constant_chroma_rms','signed_projection_on_v3')])
