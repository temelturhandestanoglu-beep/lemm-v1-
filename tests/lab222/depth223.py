"""Separate replay of D with/without synthetic depth on both software source snapshots."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

from edge_vk223 import _compile, _runner
from halo223 import BASE, REF, WEIGHTS, WIDTHS, dump_plot, run, scenes, score, sha, synthetic, ydiff


HERE=Path(__file__).resolve().parent


def register(f, depth, *, reverse=False, origin=0, target=0, trusted=True):
    # Input provenance is a hard gate. This lab never takes synthetic depth from a real session.
    out=f.copy()
    out[...,3]=-1
    if (not trusted or depth is None or origin!=target or depth.ndim!=2 or not depth.size
        or not np.isfinite(depth).all() or np.ptp(depth)<.001 or depth.min()<0 or depth.max()>1):
        return out
    z=resize(depth,*f.shape[:2])
    out[...,3]=1-z if reverse else z
    return out


def resize(a,h,w):
    ys=(np.arange(h)*2+1)*a.shape[0]//(2*h)
    xs=(np.arange(w)*2+1)*a.shape[1]//(2*w)
    return a[ys[:,None],xs]


def image_set(seed):
    for label,f,c,u,m,d in scenes(seed,'sdr8'):
        if seed==792319:
            # Different materials, right-to-left and vertically mirrored sequence.
            def mirror(a):
                return np.ascontiguousarray(a[::-1,::-1,...][...,[2,0,1,3]])
            f,c,u=map(mirror,(f,c,u))
            m,d=m[::-1,::-1],d[::-1,::-1]
        yield label,f,c,u,m,d
    f,c,u,m,d=synthetic(seed,'sdr8','straight',4,0,0,0,0,1)
    yield 'same-input-band',f,c,u,m,d
    yield 'same-input-light',f,u,u,np.zeros_like(m),d


def guided(cases, kind):
    for i,(label,f,c,u,m,d) in enumerate(cases):
        z=np.where(d<0,.25,.75).astype('f')
        if not m.any() and not label.startswith('same-input'):
            # Derive a surface map from the color silhouette, never a truth or injection mask.
            z=np.where(f[...,0]<.4,.25,.75).astype('f')
        valid=kind=='Z' and label not in ('hair','smoke','fire','foliage') and not label.startswith('move-occlusion')
        yield label,register(f,z,origin=i,target=i,trusted=valid),c,u,m,d


def grid(seed,h,w):
    # Same 97x65 input. Render either before scaling or inject on the presentation grid.
    for width in WIDTHS:
        for side in (0,1):
            f,c,u,m,d=synthetic(seed,'sdr8','straight',width,side,side,1,0,1)
            f,c,u,m,d=[resize(a,h,w) for a in (f,c,u,m,d)]
            yield f'internal-{width}-{side}',register(f,None),c,u,m,d
            cross=int(np.flatnonzero(d[0]>=0)[0])
            delta=np.broadcast_to(np.arange(w)-cross+.5,(h,w))
            band=delta if side else -delta
            mask=(band>0)&(band<width)
            test=c.copy()
            test[mask,:3]=np.rint(np.minimum(1.,c[mask,:3]+np.array([.126,.18,.0864]))*255)/255
            yield f'display-{width}-{side}',register(f,None),c,test,mask,delta


def guide_controls(seed,shader):
    f,c,u,m,d=synthetic(seed,'sdr8','straight',5,0,0,1,0,1)
    z=np.where(d<0,.25,.75).astype('f')
    alt=f.copy()
    alt[d>=0,:3]=alt[d<0,:3][0]+.015
    other=alt.copy()
    other[...,:3]+=.02
    other[m,:3]+=.18
    near=register(alt,z)
    bad=[register(f,None),register(f,z,origin=1),register(f,z,trusted=False),register(f,z*0),
         register(f,z+1),register(f,z*np.nan),register(f,np.full_like(z,np.inf)),register(f,z[:0])]
    if not all(np.array_equal(x,bad[0]) for x in bad):
        raise ValueError('untrusted guide used')
    down=resize(z,33,49)
    frames=bad+[register(f,z),register(f,1-z,reverse=True),register(f,down),
                near,register(alt,None),register(f,np.ones_like(z))]
    answers=[u]*(len(bad)+3)+[other,other,u]
    out=run(frames,answers,shader=shader)
    assert all(np.array_equal(out[j],out[0]) for j in range(len(bad)))
    assert np.array_equal(out[8],out[9]) and np.array_equal(out[0],out[13])
    assert np.array_equal(out[...,3],np.array(answers)[...,3])
    return dict(rejected_bad_guides=len(bad)-1, reverse_equal=True,
                reduced_grid_difference=int(np.count_nonzero(out[8]!=out[10])),
                matched_color_depth_effect=int(np.count_nonzero(out[11]!=out[12])))


def programs(rev):
    p='OptiScaler/dlssnr/amd/GoruntuKoruma.h'
    data=subprocess.check_output(['git','show',rev+':'+p],cwd=BASE)
    if data!=subprocess.check_output(['git','show',REF+':'+p],cwd=BASE):
        raise ValueError('product shader changed')
    src,=re.findall(r'inline constexpr char GoruntuKorumaShader\[\] =\s*R"\((.*?)\)";',data.decode(),re.S)
    src=''.join(re.split(r'\)"\s+R"\(',src))
    trial=(HERE/'depth223.hlsli').read_text()
    return src,src.replace('float3 EdgeLine(',trial+'\nfloat3 LegacyEdgeLine(')


def report(folder,seed,rev,arm):
    baseline,shader=programs(rev)
    summary=dict(seed=seed,arm=arm,source=rev,test=sha(Path(__file__).read_bytes()),guide=guide_controls(seed,shader))
    for kind in ['RGB','Z','97x65','145x97','194x130']:
        records=list(guided(image_set(seed),kind)) if 'x' not in kind else list(grid(seed,*map(int,kind.split('x')[::-1])))
        keys,f,c,u,mask,d=zip(*records)
        if len(set(keys))!=len(keys): raise ValueError('duplicate image id')
        f,c,u=map(np.stack,(f,c,u))
        meta=dict(inputs=sha(f.tobytes()+u.tobytes()),target=sha(c.tobytes()),
                  mask=sha(np.stack(mask).tobytes()),frames=len(keys))
        def render(name,code):
            meta[name]={}
            out=run(f,u,shader=code,metadata=meta[name])
            if out.tobytes()!=run(f,u,shader=code).tobytes():
                raise ValueError('unstable render')
            return out
        b=render('old',baseline)
        # Physical scale is common to all images of this resolution.
        # Neither the width of the strip nor its grid is available to the shader.
        radius=(18*f.shape[2]+96)//97
        meta['radius']=radius
        k=render('new',f'#define SCREEN_RADIUS {radius}\n'+shader)
        rows=[]
        for i,key in enumerate(keys):
            r=score(c[i],u[i],b[i],k[i],mask[i],d[i])
            r.update(frame=i,scene=key,positive=int(mask[i].any()),width=int(mask[i].sum(1).max()),
                     RGB_changes=int(np.any(k[i,...,:3]!=c[i,...,:3],axis=-1).sum()))
            rows.append(r)
        stem=f'{folder}/{arm}-{seed}-{kind}'
        with gzip.open(stem+'.csv.gz','wt',newline='') as file:
            w=csv.DictWriter(file,fieldnames=tuple(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
        pos=[r for r in rows if r['positive'] and r['GB'] is not None]
        worst=min(pos,key=lambda x:x['GB'])
        meta.update(positives=len(pos),accepted=sum(r['accepted'] for r in pos),
                    nonpositive_failures=[r['scene'] for r in rows if not r['positive'] and not r['accepted']],
                    worst=[worst['scene'],worst['GB'],worst['GU']],dark=sum(r['new_dark']>0 for r in rows),
                    spill=sum(r['spill']>0 for r in rows),verdict='GEÇTİ' if pos and all(r['accepted'] for r in rows) else 'KALDI')
        if kind in ('RGB','Z'):
            for x in (f,u,b,k):
                if x[-2].tobytes()!=x[-1].tobytes(): raise ValueError('non-identical twins')
            meta['twins']=[(r['scene'],r['accepted'],r['GB']) for r in rows[-2:]]
            if all(r['accepted'] for r in rows[-2:]): raise ValueError('ambiguous twins accepted')
            if arm=='K3' and kind=='Z':
                dump_plot(stem+'.png',worst['frame'],(c,u,b,k),'Yapay kılavuz · D · '+worst['scene'])
        summary[kind]=meta
        print(arm,kind,meta['accepted'],len(pos),meta['worst'],meta['nonpositive_failures'],flush=True)
    (folder/f'{arm}-{seed}.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--seed',type=int,choices=(22301,792319),required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    stable=subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip()
    for p in ['OptiScaler/Config.cpp','OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp']:
        if subprocess.call(['git','diff','--quiet',stable,REF,'--',p],cwd=BASE)!=1:
            raise ValueError('missing stability changes')
    a=report(args.output,args.seed,REF,'K1')
    _compile.cache_clear()
    _runner.cache_clear()
    b=report(args.output,args.seed,stable,'K3')
    for key in ['RGB','Z','97x65','145x97','194x130']:
        if a[key]!=b[key]: raise ValueError('different isolated shaders or results')
    sys.exit(1 if any(b[k]['verdict']=='KALDI' for k in ('RGB','Z','97x65','145x97','194x130')) else 0)
