"""Read repeated 8-frame captures. The source is a diagnostic baseline, never an image target."""
import argparse
from pathlib import Path
import filecmp
import numpy as np
import graph as g

def pattern():
    t,y,x=np.ogrid[:8,:320,:320]
    stripe=(x>=32+8*t)&(x<56+8*t)&(y>20)&(y<300)
    grid=np.stack(np.broadcast_arrays(32+x%32,32+y%32,32+(x^y)%32),axis=-1)
    return np.where(stripe[...,None],[240,190,100],grid).astype(np.int32),stripe


def peak(z,mask,offset=0):
    idx=np.unravel_index(np.argmax(np.where(mask,z,-1)),z.shape)
    return {'code':int(z[idx]),'t':int(idx[0])+offset,'x':int(idx[2]),'y':int(idx[1])}


def rms(v):
    return round(float(np.sqrt(np.mean(np.square(v,dtype=np.float64)))),8)


def chroma(z):
    return z[...,(0,2)]-z[...,1,None]


def measure(a,v):
    x,m=pattern()
    g.require(a.shape==v.shape==x.shape,'unexpected geometry')
    wall=np.broadcast_to(~m.any(axis=0),m.shape)
    still=wall[1:]
    source_delta=a-x
    y,xs=np.indices((320,320))
    new=m[:-1]&~m[1:]
    out={'source_rgb_rms':rms(source_delta),'wall_rgb_rms':rms(source_delta[wall]),
         'source_chroma_rms':rms(chroma(source_delta)[wall]),
         'first_rgb_rms_vs_v3':rms((a-v)[0]),'wall_n':int(wall.sum()),'reveal_n':int(new.sum())}
    pixdiff=np.max(np.abs(a-v),axis=-1)
    out['changed_vs_v3']=int(np.count_nonzero(pixdiff))
    out['max_vs_v3']=peak(pixdiff,np.ones_like(m))
    out['reveal_difference_vs_v3']=rms((a-v)[1:][new])
    out['reveal_peak_vs_v3']=peak(pixdiff[1:],new,1)
    out['frame_rms_vs_v3']=[rms(u-b) for u,b in zip(a,v)]
    out['frame_effect']=[rms(u-b) for u,b in zip(a,x)]
    for space,op in [('rgb',lambda z:z),('colour',chroma)]:
        delta=np.diff(op(a),axis=0)
        z=np.max(np.abs(delta),axis=-1)
        ref=np.max(np.abs(np.diff(op(v),axis=0)),axis=-1)
        eligible=still&(ref==0)
        introduced=eligible&(z>1)
        confirmed=int(introduced.sum())
        out[space]={'stable':int(eligible.sum()),'new':confirmed,
                    'new_peak':peak(z,introduced,1) if confirmed else None,
                    'wall_rms_step':rms(delta[still]),'wall_peak':peak(z,still,1),
                    'worse':int(((z>ref)&still).sum()),'better':int(((z<ref)&still).sum()),
                    'per_step_new':[int(k.sum()) for k in introduced]}
    grad={}
    for axis,locations in ((1,y),(2,xs)):
        mask=np.take(wall,range(1,320),axis=axis)&np.take(wall,range(319),axis=axis)
        edge=(np.take(locations,range(1,320),axis=axis-1)%16)==0
        slope=np.diff(a,axis=axis)
        relative=slope-np.diff(v,axis=axis)
        target=np.diff(x,axis=axis)
        for key,subset in [('boundary',edge),('interior',~edge)]:
            select=mask&subset
            grad[('y' if axis==1 else 'x')+'_'+key]=dict(n=int(select.sum()),edge_rms=rms(slope[select]),
                delta_vs_v3=rms(relative[select]),delta_vs_source=rms((slope-target)[select]),
                reversals=int(((np.sum(slope*target,axis=-1)<0)&select).sum()))
    out['wall_edges']=grad
    return out


def read(lab,model,power,method):
    wd=lab/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    names=(('c' if method=='v3' else 'event'),'repeat') if power=='3' else ('power','powerrep')
    prefix='' if power=='3' else 'p'+power+'-'
    paths=[]
    records=[]
    for trial in names:
        rec=g.run(lab,model,method,'stripe',trial,8,True,power)
        records.append(rec)
        paths.append(wd/f'{prefix}{model}-{method}-{trial}'/'colour.rgba')
    g.require(filecmp.cmp(*paths,shallow=False) and records[0]['measurements']==records[1]['measurements'],
              'different repeated captures or counters')
    rgba=np.fromfile(paths[0],np.uint8).reshape(8,320,320,4)
    rgb=rgba[...,:3].astype(np.int32)
    x,_=pattern()
    counts=np.any(rgb!=x,axis=-1).sum(axis=(1,2))
    g.require(counts.tolist()==[row[4] for row in records[0]['measurements']], 'wrong input or change count')
    return rgb,records


def report(lab,model,power,methods):
    g.require(methods and methods[0]=='v3' and len(set(methods))==len(methods),'unique names, V3 first')
    r={'strength':int(power),'model':model,'frames':8,'input':'stripe','methods':{}}
    for name in methods:
        a,recs=read(lab,model,power,name)
        if name=='v3':v=a
        r['methods'][name]=dict(records=recs,metrics=measure(a,v))
    return r


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('power',choices=['1','2','3'])
    p.add_argument('methods',nargs='+',choices=(*g.build.PAIRS,*g.EXTRA))
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    g.w.save(args.out,report(args.lab.resolve(),args.model,args.power,args.methods))
