"""Cedar'ın ilk gösterimindeki katkı farklarını aynı ekran konumundaki eşiyle ölç."""
import json
import os
import sys
from pathlib import Path
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[name]='1'
import numpy as np
from summary import sha,read,D,E
import onsettrace_capture as cap
import onsettrace_flat as flat

OUT=E/'onsettrace.json'
KEYS=(*cap.CASES,*flat.CASES)
LIGHT='dark/rise'
ROLES=('scene','wall')
FILTERS=('first','slot0','unit','empty','same')
EDGES=[.125,.25,.5,.75,1.,1.25,1.5,1.75,2.,2.5,3.,3.5,4.,5.,6.,8.,12.,16.,24.,32.,48.,64.]
QUANTILES=[5,25,50,75,95]
FEATURES=('grey','opposite','f_rms','other_rms','share')
BINARY=('reversed','opposed_rgb','stronger_other','sum_error_over1')


def unpack(packet):
    assert packet.dtype==np.uint8 and packet.shape[:3]==(4,2,6) and packet.shape[-1]==3
    lo,hi,other,high=packet.astype(np.int32)
    a=np.concatenate((lo+256*hi,other+256*high),axis=-1)
    value=(a&32767)-16384
    assert abs(value).max()<=16320
    bits=(a>>15).astype(bool)
    n,full,b0,valid,empty,slot=np.moveaxis(bits,-1,0)
    assert (n|~full).all() and (b0|~valid).all() and not (valid&empty).any()
    assert (slot[0]==slot[1]).all() and (slot[:,1:]!=slot[:,:-1]).all()
    assert not n[1].any() and valid[1].all() and b0[1].all()
    return bits,value.astype(float)/64.


def counts(bits):
    n,full,b0,valid,empty,slot=bits.T
    active=n&b0
    by_valid=lambda mask:[int((mask&flag).sum())for flag in (~valid,valid)]
    return dict(centres=len(n),b0_n0=by_valid(~n&b0),b0_nplus=by_valid(active),
                b0_n1=by_valid(full&b0),b0_nplus_empty=int((active&empty).sum()),
                unit_empty=int((full&b0&empty).sum()),active_slot0=int((active&~slot).sum()))


def gates(bits):
    n,full,b0,valid,empty,slot=bits.T
    k=n&b0
    assert not (k&valid).any()
    return dict(first=k,slot0=k&~slot,unit=k&full,empty=k&empty,same=k&full&empty&~slot)


def metrics(values):
    # Eş olaysızdır ve aynı karedeki aynı merkezi gösterir.
    (f,o),(ref_f,ref_o)=[np.split(t,2,axis=1)for t in values]
    def opp(z):return z[:,[0,2]]-z[:,1:2]
    def peak(z):return abs(opp(z)).max(1)
    def dot(a,b):return (a*b).sum(1)
    def rms(z):return np.sqrt(dot(z,z)/3.)
    diff=o-f
    alter=f+o-ref_f-ref_o
    ef,eo=dot(f,f),dot(o,o)
    energy=ef+eo
    common=diff.mean(1)
    return dict(grey=abs(common),signed_grey=common,opposite=peak(diff),delta_rms=rms(diff),
                f_rms=rms(f),other_rms=rms(o),energy=energy,
                share=np.divide(eo,energy,out=np.zeros_like(eo),where=energy>0.),
                f_chroma=peak(f),other_chroma=peak(o),hue_norm_error=abs(peak(f)-peak(o)),
                f_error=rms(f-ref_f),other_error=rms(o-ref_o),sum_grey=abs(alter.mean(1)),
                sum_chroma=peak(alter),sum_rms=rms(alter),
                reversed=dot(opp(f),opp(o))<0.,opposed_rgb=dot(f,o)<0.,
                stronger_other=eo>ef,sum_error_over1=peak(alter)>1.)


def hist_bins(name):
    if name=='share':return np.arange(1,20)/20.
    if name=='energy':return np.square(EDGES)
    if name=='signed_grey':return np.r_[-np.array(EDGES)[::-1],0.,EDGES]
    return np.array(EDGES)


def describe(measures,select):
    n=int(select.sum())
    assert n>0
    m={}
    ids=[]
    for name,x in measures.items():
        if name in BINARY:continue
        z=x[select]
        assert np.isfinite(z).all()
        edges=hist_bins(name)
        bins=np.searchsorted(edges,z,side='right')
        m[name]=dict(mean=float(z.mean()),percentiles=np.percentile(z,QUANTILES).tolist(),
                    lo=float(z.min()),hi=float(z.max()),hist=np.bincount(bins,minlength=len(edges)+1).tolist())
        if name in FEATURES:ids.append(bins)
    keys,numbers=np.unique(np.column_stack(ids),axis=0,return_counts=True)
    return dict(n=n,counts={k:int(measures[k][select].sum())for k in BINARY},metrics=m,
                joint=np.column_stack((keys,numbers)).tolist())


def overlap(a,b):
    def cells(x):return {tuple(t[:-1]):t[-1]/x['n'] for t in x['joint']}
    left,right=cells(a),cells(b)
    joint=sum(min(v,right.get(k,0.))for k,v in left.items())
    m={k:float(np.minimum(np.array(t['hist'])/a['n'],np.array(b['metrics'][k]['hist'])/b['n']).sum())
       for k,t in a['metrics'].items()}
    return dict(joint=joint,metrics=m)


def merge(rows):
    from collections import Counter
    cells=Counter()
    for r in rows:
        cells.update({tuple(a[:-1]):a[-1]for a in r['joint']})
    metrics={k:dict(hist=np.sum([r['metrics'][k]['hist']for r in rows],axis=0).tolist())
             for k in rows[0]['metrics']}
    return dict(n=sum(r['n']for r in rows),metrics=metrics,joint=[[*k,v]for k,v in sorted(cells.items())])


def pooled(records):
    by_name={key:{tag:merge([records[net+'/'+key]['sections'][tag]for net in cap.NETS])
                  for tag in FILTERS}for key in KEYS}
    return {key:{tag:overlap(m,by_name[LIGHT][tag])for tag,m in table.items()}
            for key,table in by_name.items()if key!=LIGHT}


def read_data(root,meta,net):
    src=root/(net+'.bin')
    item=meta['networks'][net]
    assert sha(src)==item['raw_sha256']
    a=np.fromfile(src,dtype=np.uint8)
    result={}
    for key,n in item['sizes'].items():
        packet,a=a[:144*n].reshape(4,2,6,n,3),a[144*n:]
        result[key]=unpack(packet)
    assert len(a)==0
    return result


def compare_flags(rows,key):
    for role in ROLES:
        for a,b in zip(rows[role],key[role],strict=True):
            for field in ('centres','b0_n0','b0_nplus','b0_n1'):
                assert a[field]==b[field],(role,field,a[field],b[field])
            assert a['b0_nplus_empty']==b['b0_nplus_trust'][0]
            assert a['unit_empty']==sum(count for b0,n,v,t,count in b['cells']if b0==0 and n==5 and t==0)


def run(first,second):
    primary,extra=[json.loads((p/'record.json').read_text())for p in (first,second)]
    assert extra['primary']==sha(first/'record.json')
    archive=read('freshtrace')['cases']
    records={}
    for net in cap.NETS:
        blocks={**read_data(first,primary,net),**read_data(second,extra,net)}
        for key,(bits,values)in blocks.items():
            name=net+'/'+key
            flags={r:[counts(z)for z in t]for r,t in zip(ROLES,bits,strict=True)}
            if key in cap.CASES:compare_flags(flags,archive[name])
            masks=gates(bits[0,0])
            measure=metrics(values[:,0])
            sections={k:describe(measure,mask)for k,mask in masks.items()if mask.any()}
            records[name]=dict(flags=flags,sections=sections)
            print(name,[(k,r['n'])for k,r in sections.items()],
                  [round(sections['first']['metrics'][s]['percentiles'][2],4)for s in (*FEATURES,'sum_chroma')],flush=True)
    comparisons={}
    for net in cap.NETS:
        light=records[net+'/'+LIGHT]['sections']
        for key in KEYS:
            if key==LIGHT:continue
            wall=records[net+'/'+key]['sections']
            comparisons[net+'/'+key]={t:overlap(wall[t],light[t])for t in FILTERS if t in wall and t in light}
    return dict(strength=3.,source=sha(Path(__file__)),test=sha(D/'test_onsettrace.py'),
                capture=primary,flat=extra,frames=primary['frames']+extra['frames'],numpy=np.__version__,
                edges=EDGES,percentiles=QUANTILES,features=list(FEATURES),light=LIGHT,
                records=records,overlap=comparisons,pooled=pooled(records))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    result=run(*[Path(p).resolve()for p in sys.argv[1:]])
    OUT.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')
