"""Repeat measurement, at native size, in the isolated instrumented client."""
import argparse, json, os, shutil, subprocess as sp
from pathlib import Path
import numpy as np
import game_deps as g
import game_target as target
import installer
from game.proof import performance, codes, floats

def acquire(home,display,level,w,h):
    e=g.env(g.ROOT,home)
    for k in list(e):
        if k.startswith('G2_'):del e[k]
    for k in ('DISPLAY','XAUTHORITY','SDL_VIDEODRIVER','LIBGL_ALWAYS_SOFTWARE','LP_NUM_THREADS'):
        e[k]=display[k]
    binary=installer.LIVE/'neverball-g2'
    model=installer.LIVE/'fast.g2'
    data=g.ROOT/'stock/data'
    e.update(G2_TARGET='1',G2_PRIVATE_XVFB='1',G2_MODEL=str(model),G2_ROUTE='2',
             G2_SECONDS='1',G2_MIN='165',G2_TIMING='0',G2_CAPTURE='0',G2_DEADLINE='600')
    cfg=home/'.neverball'
    cfg.mkdir()
    (cfg/'neverballrc').write_text(f'width {w}\nheight {h}\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    record=dict(level=level,model=installer.sha(model),binary=installer.sha(binary),valid=False,
                sol=installer.sha(data/(level+'.sol')),resolution=[w,h])
    try:
        with (home/'run.log').open('xb') as log:
            p=sp.run([binary,'-d',data,'-l',level+'.sol'],env=e,cwd=home,
                     stdout=log,stderr=sp.STDOUT,timeout=660)
        r=performance(home)
        frames=target.assess(home)
        record.update(inputs=r['inputs'],tick=r['tick'],counts=r['counts'],errors=r['errors'],
                      driver=r['driver'],frames=frames,exit=p.returncode)
        record['valid']=bool(p.returncode==0 and not r['counts']['missed'] and not r['errors'] and
            len(frames)==3 and r['inputs']>0 and len({f['tick'] for f in frames})==3 and
            all(len({f['hashes'][k] for f in frames})==3 for k in ('X','T')) and
            all(f['valid'] and f['size']==[w,h] and f['edge_n']>=64 and f['pixels']-f['edge_n']>=64 and
                'presented' in f['rgb8_max'] for f in frames))
    except (OSError,ValueError,sp.TimeoutExpired) as exc:
        record['failure']=type(exc).__name__
    with (home/'measure.json').open('x') as fp:json.dump(record,fp,allow_nan=False)
    return record

def tile(fn,x,size=128):
    if size<4 or size%4:raise ValueError('aligned size')
    y=np.empty_like(x)
    for j in range(0,x.shape[1],size):
        lo=max(0,j-4)
        hi=min(x.shape[1],j+size)
        y[:,j:hi]=fn(x[:,lo:hi+4])[:,j-lo:hi-lo]
    return y

def ratio(rows):
    summary={}
    if not rows:return summary
    for name in rows[0]:
        summary[name]={}
        for mk in rows[0][name]:
            values=np.array([m[name][mk]-m['live'][mk] for m in rows])
            ci=np.percentile(np.random.default_rng(2027).choice(values,(4000,len(rows))).mean(1),[2.5,97.5])
            summary[name][mk]=dict(n=len(rows),mean=float(np.mean([m[name][mk] for m in rows])),
                  difference=float(values.mean()),min=float(values.min()),worst=int(values.argmin()),ci=ci.tolist())
    return summary

def score(home,controls):
    m=json.loads((home/'measure.json').read_text())
    if not m['valid']:return m
    output=target.assess(home,{k:(lambda x,fn=fn:tile(fn,x)) for k,fn in controls.items()})
    for a,b in zip(m['frames'],output,strict=True):
        if a['hashes']!=b['hashes'] or not b['valid']:raise ValueError('evidence changed')
        w,h=b['size']
        rgb=lambda k:np.fromfile(home/(str(b['frame'])+k+'.rgba'),'u1').reshape(h,w,4)[::-1,:,:3]
        y=codes(tile(controls['F_float'],floats(rgb('X'))[None]))[0]
        b['expected_max']=int(abs(y.astype('i2')-rgb('Y')).max())
        if b['expected_max']>1:m['valid']=False
    m['frames']=output
    m['mean']={k:{n:float(np.mean([f['scores'][k][n] for f in output])) for n in v}
               for k,v in output[0]['scores'].items()}
    return m

def run(folder,job,widths):
    import holdout
    import torch
    torch.set_num_threads(1)
    holdout.verify()
    levels=holdout.LEVELS
    if job=='acquire':
        with installer.locked(False):
            installer.audit()
            folder.mkdir(exist_ok=False,parents=True)
            if shutil.disk_usage(folder).free < 1.1*sum((w*w*9//16)*4*14*24 for w in widths):
                raise OSError('insufficient space')
            with g.display(g.env(g.ROOT,folder/'server'),folder/'xvfb',2784,1632) as display:
                for w in widths:
                    for i,level in enumerate(levels):
                        m=acquire(folder/str(w)/f'L{i}',display,level,w,w*9//16)
                        print(w,level,m['valid'],[round(f['raw']-f['trained'],7) for f in m.get('frames',[])],flush=True)
        return
    controls=holdout.game_controls()
    controls={k:controls[k] for k in ('classic','local25','A1','game_color','game_refit','game_pixel','F_random','F_float')}
    x=np.random.default_rng(2027).random((1,296,64,3),dtype='f')
    checks={k:float(abs(v(x)-tile(v,x)).max()) for k,v in controls.items()}
    if max(checks.values())>5e-5:raise ValueError('tile alignment')
    for w in widths:
        cases=[]
        for i,level in enumerate(levels):
            home=folder/str(w)/f'L{i}'
            if job=='partial' and not (home/'measure.json').is_file():continue
            file=home/'score.json'
            if file.exists():row=json.loads(file.read_text())
            else:
                row=score(home,controls)
                with file.open('x') as out:json.dump(row,out,allow_nan=False)
            if row['level']!=level or row['resolution']!=[w,w*9//16] or row['model']!=installer.sha(installer.standard_model()):
                raise ValueError('mismatch')
            cases.append(row)
            print(w,level,row['valid'],flush=True)
        if len(cases)!=len(levels):continue
        valid=[c for c in cases if c['valid']]
        record=dict(checks=checks,resolution=w,levels=cases,valid_levels=[m['level'] for m in valid],
                    paired=ratio([m['mean'] for m in valid]))
        holdout.ev.save(folder/(str(w)+'.json.gz'),record)
        print('summary',w,record['paired'].get('X',{}).get('mae'),flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('job',choices=['acquire','partial','score'])
    cli.add_argument('directory',type=Path)
    cli.add_argument('--width',choices=[1920,2560],type=int)
    a=cli.parse_args()
    run(g.private(a.directory),a.job,[a.width] if a.width else [1920,2560])
