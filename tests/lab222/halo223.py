"""Paired guard experiment. This is a lab program, never part of the installer."""
from pathlib import Path
import argparse
import csv
import gzip
import os
import json
import subprocess
import sys

import numpy as np

from edge_vk223 import BASE, run, sha, source

ROOT = Path(__file__).resolve().parent
WEIGHTS = np.array([.2126, .7152, .0722], 'd')
WIDTHS = (1, 2, 3, 4, 5, 8, 12, 16)
SHAPES = ('straight', 'slope', 'curve', 'broken', 'corner')
REF = '63312fbb6eed0e4ce8f803119dc171c88f5ac9be'


def program(label):
    original = source()
    key = 'float3 EdgeLine('
    assert original.count(key) == 1
    code = (ROOT/'side223.hlsli').read_text()
    # The original implementation is retained as LegacyEdgeLine (K0).
    if label == 'C':
        code = code.replace('Consensus(', 'EdgeLine(')
    else:
        code = code.replace('GuardSide(', 'EdgeLine(')
    return original.replace(key, f'#define CONSENSUS {int(label=="C")}\n#define AXES {8 if label == "A" else 16}\n' +
                            code + '\nfloat3 LegacyEdgeLine(')


def synthetic(seed, kind, shape, width, side, reverse, tint, soft, low, t=0, motion='still'):
    # All pixels are rendered in the active grid. F and C differ even in clean areas.
    # There is no inference, the known surplus is injected just before Surface/Apply.
    rng = np.random.default_rng(seed)
    y, x = np.indices((65, 97), dtype='f')
    center = 48 + rng.uniform(-3, 3)
    dx, dy = x - center, y - 32
    if motion != 'still':
        camera = {'pan': t*2, 'both': t*1.5, 'subpixel': t*.19, 'turn': min(t,3)*8,
                  'cut': 22*(t>=4), 'stop': min(t,3)*4}.get(motion, 0)
        dx = dx - camera + (t*3 if motion in ('both', 'object') else 0)
    if seed != 22301:
        dy = -dy + rng.uniform(-6, 6)
    d = {'straight': dx, 'slope': (dx + (.5 if seed == 22301 else -.73)*dy) / np.hypot(1, .5 if seed == 22301 else .73),
         'curve': np.hypot(dx + 24, dy) - 25, 'broken': dx + 11*((y//11)%2),
         'corner': (dx + .65*abs(dy))/np.hypot(1,.65)}[shape]
    if motion == 'occlusion' and t >= 4:
        d = dx + 17.
    dark = (d < 0) ^ bool(reverse)
    ink = np.array([.16,.14,.19] if seed==22301 else [.10,.15,.13])
    wall = np.array([.58,.61,.56] if seed==22301 else [.72,.63,.50])
    f = np.where(dark[...,None], ink, wall)
    if motion == 'flash' and t==3:
        f = f + .16
    if motion == 'night' and t>=3:
        f = f * .4
    if motion == 'edge':
        f = np.where((x<3)[...,None],ink,wall)
        d = x - 3
        dark = d < 0
    if motion == 'texture':
        f += (rng.normal(0,.017,d.shape) + .01*np.sin(x*.7))[...,None]
    if motion == 'letterbox':
        f[(y<5)|(y>=60)] = 0
    # Preserve a chromatic, material-specific edit. Do not use F as a quality target.
    c = f + np.where(dark[...,None], [.028,.024,.017], [-.012,-.009,-.004])
    scale = {'sdr8':255,'sdr10':1023,'linear':0}[kind]
    amp = .18 if low else .64
    band = d if side else -d
    mask = ((d>=0)==bool(side)) & (band < width)
    if motion == 'letterbox':
        mask &= (y>=5)&(y<60)
    glow = amp * np.where(mask, np.maximum(0,1-band/width) if soft else 1., 0.)
    if not mask.any():
        raise ValueError('empty geometry')
    u = c + glow[...,None] * ([.7,1.,.48] if tint else [1.,1.,1.])
    alpha = (x+3*y+t)%128 / 128.
    def encode(a):
        rgb = np.rint(np.clip(a,0,1)*scale)/scale if scale else 2.5*a
        return np.dstack((rgb,alpha)).astype('f')
    return encode(f), encode(c), encode(u), mask, d


def controls(seed):
    rng = np.random.default_rng(seed)
    y,x = np.indices((65,97))
    for name in ('hair','wire','foliage','rim','sun','fire','neon','fog','bloom','metal','wet',
                 'cross','map','subtitle','menu','stone','skin','cloth','two','smoke','emissive-edit'):
        c = 46 + (seed!=22301)*4
        dx=x-c
        r=np.hypot(dx,y-25)
        f = np.where(dx<0, .12, .55)
        if name in ('wire','hair','foliage'):
            f=np.where((x+(y//4 if name=='hair' else y%9 if name=='foliage' else 0))%9==0,.84 if name=='wire' else .46,f)
        elif name in ('rim','neon','sun','fire','bloom','wet','metal'):
            f=np.clip(f+np.exp(-((dx+2 if name in ('rim','metal','wet') else r-8)/
                                (6 if name in ('bloom','sun') else 1.5))**2)*.67,0,.97)
        elif name in ('cross','subtitle','map','menu'):
            strokes = (abs(r-13)<1 if name=='map' else (x==c)|(y==32) if name=='cross' else (x%6<2)&(y>35)&(y<50))
            f=np.where(strokes,.97,f)
        elif name=='two':
            f=np.where((dx>=0)&(dx<6),.65,.15)
        elif name in ('smoke','fog'):
            f=.55*f+.18+.12*np.sin(x/9)*np.cos(y/6)
        elif name in ('stone','skin','cloth'):
            f=np.clip(f+rng.normal(0,.04,f.shape),.04,.88)
        base=np.dstack((f,f*.93,f*.85,(x+y)%64/64)).astype('f')
        goal=base.copy()
        goal[...,:3]=np.clip(base[...,:3]*1.04+.01,0,1)
        if name=='emissive-edit':
            # Ambiguous: an intended local enhancement can resemble the artifact exactly.
            goal[:,c-4:c,:3]+=.26
        yield name,base,goal,goal.copy(),np.zeros_like(f,bool),dx


def scenes(seed,kind):
    for sh in SHAPES:
        for i,w in enumerate(WIDTHS):
            for side in (0,1):
                for rev in (0,1):
                    for variant in range(4):
                        tint, soft = variant>>1, variant&1
                        low=(i+side+rev+tint+soft)%2
                        key = f'{sh}-{w}-{side}-{rev}-{tint}-{soft}-{low}'
                        yield key, *synthetic(seed,kind,sh,w,side,rev,tint,soft,low)
    for motion in ('pan','object','both','subpixel','turn','stop','occlusion','cut','flash','night','texture','edge','letterbox'):
        for t in range(8):
            yield f'move-{motion}-{t}', *synthetic(seed,kind,'straight',4,0,0,1,0,1,t,motion)
    yield from controls(seed)


def ydiff(a,b):
    return (a[...,:3].astype('d')-b[...,:3])@WEIGHTS


def score(c,u,b,k,m,d):
    if not all(v.shape==c.shape and np.isfinite(v).all() for v in (b,u,k,c)):
        raise ValueError('malformed image')
    if m.shape != c.shape[:2] or not np.array_equal(u[~m],c[~m]):
        raise ValueError('wrong mask')
    r={}
    for tag,img in [('U',u),('B',b),('K',k)]:
        e=ydiff(img,c)
        h,neg=np.maximum(e,0),np.maximum(-e,0)
        r.update({tag+'H':h.sum(),tag+'D':neg.sum(),tag+'E':abs(e).sum(),
                  tag+'leftH':h[d<0].sum(),tag+'rightH':h[d>=0].sum(),
                  tag+'leftD':neg[d<0].sum(),tag+'rightD':neg[d>=0].sum(),
                  tag+'peak':h.max(),tag+'area':(h>=1/255).sum(),
                  tag+'columnSpan':(h>=1/255).sum(axis=0).max(),
                  tag+'span':(h>=1/255).sum(axis=1).max(),
                  tag+'rgb':np.abs(img[...,:3]-c[...,:3]).sum(dtype='d'),
                  tag+'p95':np.percentile(h,95),tag+'p99':np.percentile(h,99)})
    r['new_dark']=int((ydiff(k,c)<np.minimum(ydiff(b,c),0.)).sum())
    # Whole-frame H can fall while a clean pixel across the edge becomes white.
    r['new_light']=int((ydiff(k,c)>np.maximum(ydiff(b,c),0.)).sum())
    r['clean_to_error']=int((np.all(b==c,axis=2)&np.any(k!=c,axis=2)).sum())
    r['spill']=int(np.any(k[~m]!=c[~m],axis=1).sum())
    r['alpha']=int(np.count_nonzero(k[...,3]!=u[...,3]))
    for tag in ('B','U'):
        r['G'+tag]=100*(1-r['KH']/r[tag+'H']) if r[tag+'H']>0 and m.any() else None
    r['accepted']=int(not (r['new_dark'] or r['spill'] or r['alpha'] or
                           r['new_light'] or r['clean_to_error']) and
                      r['KcolumnSpan']<=r['BcolumnSpan'] and
                      r['KH']<=.1*r['BH'] and r['KE']<=.1*r['BE'] and r['KD']<=r['BD'] and
                      r['Krgb']<=r['Brgb'] and r['Kpeak']<=r['Bpeak'] and
                      r['Karea']<=r['Barea'] and r['Kspan']<=r['Bspan'] and
                      r['Kp95']<=r['Bp95'] and r['Kp99']<=r['Bp99'])
    return r


def mutants():
    f,c,u,m,d=synthetic(22301,'sdr8','straight',5,0,0,0,0,1)
    black=c.copy()
    black[m,:3]=0
    natural=c.copy()
    natural[:,60:64,:3]=0
    # Two adjacent frames must both pass. A no-op and an alternating fix fail independently.
    trials={'noop':[u,u],'bypass':[f,f],'darken':[c*.78]*2,'blur':[(c+np.roll(c,1,1))*.5]*2,
            'black':[black]*2,'shift':[np.roll(c,3,axis=1)]*2,'alternate':[c,u],
            'light':[natural]*2,'target':[c,c]}
    result={key:all(score(c,u,u,k,m,d)['accepted'] for k in frames) for key,frames in trials.items()}
    if [k for k,v in result.items() if v]!=['target']:
        raise ValueError(result)
    return result


def dump_plot(path, index, frames, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    c,u,b,k=[v[index] for v in frames]
    fig,axes=plt.subplots(2,4,figsize=(12,4.8),layout='constrained')
    for ax,a,name in zip(axes[0],(c,u,b,k),('C · temiz hedef','U · enjeksiyon','B · 2.1.22','K · aday')):
        ax.imshow(np.clip(a[...,:3],0,1),interpolation='nearest')
        ax.set_title(name)
        ax.axis('off')
    ax=axes[1,0]
    for a,name in zip((u,b,k,c),'UBKC'):
        ax.plot(a[len(a)//2,:,:3]@WEIGHTS,label=name)
    ax.set_title('Orta satır · Y')
    ax.legend(fontsize=7)
    ax.set_xlabel('x (px)')
    for ax,a,name in zip(axes[1,1:],(u,b,k),'UBK'):
        im=ax.imshow(ydiff(a,c),cmap='bwr',vmin=-.4,vmax=.4,interpolation='nearest')
        ax.set_title(name+' − C')
        ax.axis('off')
    fig.colorbar(im,ax=axes[1,1:],shrink=.65)
    fig.suptitle(title)
    fig.savefig(path,dpi=134)
    plt.close(fig)


def execute(folder, seed, kind, entry):
    cases=list(scenes(seed,kind))
    labels,f,c,u,m,d=zip(*cases)
    f,c,u=np.stack(f),np.stack(c),np.stack(u)
    meta=dict(seed=seed,kind=kind,entry=entry,tool=sha(Path(__file__).read_bytes()),
              source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip(),
              frames=len(cases),input_sha256=sha(f.tobytes()+u.tobytes()),target_sha256=sha(c.tobytes()),
              mask_sha256=sha(np.stack(m).tobytes()),runs={})
    def paired(name,program):
        data={}
        opts=dict(shader=program,entry=entry,hdr=kind=='linear')
        out=run(f,u,metadata=data,**opts)
        if out.tobytes()!=run(f,u,**opts).tobytes():
            raise ValueError('unstable '+name)
        meta['runs'][name]=dict(data,repeats=2)
        return out

    b=paired('B','hlsl')
    if 'LEMMY_222_ZIP' in os.environ:
        dxbc=paired('package','dxbc')
        meta['package_max_abs']=float(abs(dxbc-b).max())
        for i,name in enumerate(labels):
            meta.setdefault('dxbc_by_frame',[]).append([name,float(abs(dxbc[i]-b[i]).max())])
    # K0 compiles the trial function, with the original implementation still selected.
    disabled=program('B').replace('float3 EdgeLine(', 'float3 DisabledSide(').replace('float3 LegacyEdgeLine(', 'float3 EdgeLine(')
    if paired('K0',disabled).tobytes()!=b.tobytes():
        raise ValueError('disabled path changed')
    prefix=folder/f'{seed}-{kind}-{entry}'
    # Apply also converts SDR code to linear and back. Compare with the clean target
    # in that very same output domain, keeping the exact representation gate.
    original_c, original_u = c,u
    if entry=='Apply':
        conversion=source().replace('dot(EdgeLine(int2(id.xy),f,a.rgb,false),luma)', 'dot(a.rgb,luma)')
        def convert(image):
            return run(f,image,entry=entry,shader=conversion)
        original_c,original_u=convert(c),convert(u)
        meta['clean_conversion_delta']=float(abs(original_c-c).max())
    for lab in ('A','B','C'):
        k=paired('candidate-'+lab,program(lab))
        raw=[]
        for i,name in enumerate(labels):
            r=score(original_c[i],original_u[i],b[i],k[i],m[i],d[i])
            # A clean target need not be darkened just because the old filter darkened it.
            delta=ydiff(k[i],original_c[i])
            r.update(frame=i,scene=name,positive=int(m[i].any()),
                     control_changes=int(np.any(k[i]!=original_c[i],axis=2).sum()) if not m[i].any() else 0,
                     edgemax=float(np.max(np.abs(np.diff(delta,axis=1)))),
                     detail_energy=float(np.mean(np.diff(k[i,...,:3]@WEIGHTS,axis=1)**2)),
                     chroma_error=float(abs(np.ptp(k[i,...,:3],axis=-1)-np.ptp(c[i,...,:3],axis=-1)).max()),
                     temporal_jump=float(np.abs(delta-ydiff(k[i-1],original_c[i-1])).max())
                        if name.startswith('move-') and not name.endswith('-0') else None)
            raw.append(r)
        pos=[r for r in raw if r['positive'] and r['GB'] is not None]
        worst=min(pos,key=lambda r:r['GB'])
        stem=f'{prefix}-{lab}'
        with gzip.open(stem+'.csv.gz','wt',newline='') as stream:
            w=csv.DictWriter(stream,fieldnames=tuple(raw[0]))
            w.writeheader()
            w.writerows(raw)
        result=dict(measurable=len(pos),accepted=sum(r['accepted'] for r in pos),
                    dark_frames=sum(r['new_dark']>0 for r in raw),spill_frames=sum(r['spill']>0 for r in raw),
                    clean_failed=[r['scene'] for r in raw if not r['positive'] and not r['accepted']],
                    worst=[worst['scene'],worst['GB'],worst['GU'],worst['frame']],
                    groups={})
        for group in (*SHAPES,'move'):
            rows=[r for r in pos if r['scene'].startswith(group+'-')]
            result['groups'][group]=[len(rows),sum(r['accepted'] for r in rows),min(r['GB'] for r in rows)]
        result['verdict']='GEÇTİ' if len(pos)>0 and all(r['accepted'] for r in raw) else 'KALDI'
        meta[lab]=result
        print(prefix.name,lab,result,flush=True)
        if entry=='Surface' and kind=='sdr8' and lab in ('B','C'):
            for label,i in [('worst',worst['frame']),('straight',labels.index('straight-12-0-0-0-0-0')),
                            ('light',labels.index('emissive-edit'))]:
                dump_plot(stem+'-'+label+'.png',i,(c,u,b,k),f'Sentetik SDR · {seed} · {labels[i]} · {lab}')
            with open(stem+'-profile.csv','w') as stream:
                stream.write('scene,x,C,U,B,K\n')
                for i in (worst['frame'],labels.index('straight-12-0-0-0-0-0'),labels.index('emissive-edit')):
                    for x in range(c.shape[2]):
                        stream.write(','.join(map(str,[labels[i],x]+[v[i,32,x,:3]@WEIGHTS for v in (c,u,b,k)]))+'\n')
    prefix.with_suffix('.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n')
    return all(meta[lab]['verdict']=='GEÇTİ' for lab in ('A','B','C'))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--seed',type=int,choices=[22301,92317,792319],required=True)
    parser.add_argument('--kind',choices=['sdr8','sdr10','linear'],default='sdr8')
    parser.add_argument('--entry',choices=['Apply','Surface'],default='Surface')
    args=parser.parse_args()
    for p in ['OptiScaler/dlssnr/amd/GoruntuKoruma.h','OptiScaler/dlssnr/backend/Profile221.h']:
        if subprocess.check_output(['git','show',REF+':'+p],cwd=BASE)!=(BASE/p).read_bytes():
            raise RuntimeError('unverified reference source')
    args.output.mkdir(exist_ok=True,parents=True)
    print('Mutant acceptance',mutants(),flush=True)
    sys.exit(0 if execute(args.output,args.seed,args.kind,args.entry) else 1)
