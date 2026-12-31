"""Uncaptured AB/BA/AB, two independent long sessions and a finite software diagnostic."""
import os,math,time,subprocess as sp
from pathlib import Path
import numpy as np
from game import proof
import game_deps as g,hardware,trials,package32 as pkg
from identity import candidate,atomic,sha,WORK
SIZES=((1920,1080),(2560,1440))
ORDERS=((1,2),(2,1),(1,2))

def describe(rows):
    if not len(rows):return dict(seconds=0,unique=0,low1=None)
    ms=rows['ms']
    k=math.ceil(len(ms)*.01)
    slow=np.sort(ms)[-k:]
    return dict(seconds=float(ms.sum()/1000),unique=len(np.unique(rows['tick'][rows['tick']>0])),
                low1=1000/float(slow.mean()) if slow.mean() else None,low_n=k,
                expected=int(rows['on'].sum()),processed=int(rows['applied'].sum()))

def extra(home,r):
    a=proof.rows(home)
    play=a[a['play']==1]
    r['credited']=describe(play[120:])
    r['enabled']=describe(play[play['applied']==1])
    r['frame_ids_ok']=bool(len(a)>0 and np.all(np.diff(a['frame'])==1) and not np.any(a['applied']>a['on']))
    r['after_enable_off']=int(sum(play['applied'][np.argmax(play['applied']):]==0))
    r['measured_photons']=False
    r['last_minute_rss_delta_KiB']=int(r['rss_KiB'][-1]-r['minute_rss_KiB'][-1]) if r['minute_rss_KiB'] else None
    if not r['frame_ids_ok'] or any(home.glob('*.rgba')):raise ValueError('bad frame id or captured benchmark')
    return r

def guard():
    # Respect other game, training or build processes, never terminate them.
    for f in Path('/proc').glob('[0-9]*/cmdline'):
        if f.parent.name==str(os.getpid()):continue
        try:argv=f.read_bytes().split(b'\0')
        except OSError:continue
        args=[os.path.basename(v) for v in argv[:4]]
        if args[0] in (b'neverball-s32',b'neverball-g2',b'neverball',b'make',b'cc1plus',b'cc1',b'zig') or (
            args[0].startswith(b'python') and any(v in (b'learn32.py',b'opponent32.py',b'wide32.py',b'train',b'install') for v in args[1:])):
            raise RuntimeError('overlapping game, training or compiler')

def native(name,long=False):
    hardware.require_native()
    out=pkg.new('stability' if long else 'perf')
    pack=pkg.location(name)
    plan=[(1,2560,1440,r) for r in (5,4)] if long else [
        (i,w,h,r) for i,order in enumerate(ORDERS,1) for w,h in SIZES for r in order]
    result=[]
    with pkg.lock(True,'research'),pkg.lock(True):
        receipt=pkg.audit(name)
        for i,w,h,r in plan:
            guard()
            dst=out/f'{i}-{w}-{r}'
            dst.mkdir()
            env={k:v for k,v in g.env(pkg.SDK,dst).items() if not k.startswith('G2_')}
            env.update(G2_WIDTH=str(w),G2_HEIGHT=str(h),G2_ROUTE=str(r),G2_TIMING=str(int(not long)),
                G2_FULL=str(int(not long)),G2_MODEL=str(pack/'weights.g2'),G2_CAPTURE='0',G2_KEY='F3',
                G2_SECONDS='1801' if long else '130',G2_DEADLINE='4800' if long else '960',SDL_VIDEODRIVER='x11')
            cfg=dst/'.neverball'
            cfg.mkdir()
            (cfg/'neverballrc').write_text(f'width {w}\nheight {h}\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
            binary=pack/'neverball-s32'
            meta=dict(width=w,height=h,route=r,level='map-easy/easy',capture=False,model=sha(pack/'weights.g2'),binary=sha(binary))
            atomic(dst/'run.json',meta)
            with hardware.samples() as vram,(dst/'run.log').open('xb') as log:
                sp.run([binary,'-d',pkg.SDK/'stock/data','-l','map-easy/easy.sol'],env=env,stdout=log,stderr=log,
                        timeout=int(env['G2_DEADLINE'])+90,cwd=dst,check=True)
            status=extra(dst,proof.performance(dst))
            status.update(run=meta,adapter_samples=vram)
            status['identity']=pkg.check_run(dst,status,receipt,r!=1)
            atomic(dst/'stats.json',status)
            if long:
                if not durable(status,r):raise ValueError('incomplete long run')
            else:hardware.validate(status,w,h,r)
            result.append(status)
    atomic(out/'bundle.json',result)
    return dict(path=str(out.relative_to(pkg.ROOT)),runs=len(result),measured_direct_latency=False)

def durable(r,route):
    c=r['counts']
    if (not r['frame_ids_ok'] or r['errors'] or c['missed'] or r['resolution']!=[2560,1440] or
            r['all_play']['seconds']<1800 or not r['minute_rss_KiB']):return False
    if route==5:return r['enabled']['seconds']>=1800 and r['after_enable_off']==0 and c['off']<=1
    return route==4 and c['resizes']>=2 and c['toggles']>=2 and c['reentries']>1 and c['off']>0 and c['on']>0

def quick(names):
    """Short no-capture diagnostics do not satisfy the benchmark or warm-up."""
    out=pkg.new('software')
    records=[]
    with pkg.lock(True,'research'),pkg.lock(True),g.display(g.env(pkg.SDK,out/'display'),out/'xvfb',2560,1440) as display:
        for name in names:
            pack=pkg.location(name)
            receipt=pkg.audit(name)
            for w,h in SIZES:
                for route in [1,2]:
                    guard()
                    dst=out/f'{name}-{w}-{route}'
                    r=trials.run(pack/'neverball-s32',pack/'weights.g2',dst,route,(w,h),1,4,sdk=pkg.SDK,
                             private_display=display,capture=False,deadline=220)
                    r['identity']=pkg.check_run(dst,r,receipt,route==2)
                    extra(dst,r)
                    if 'llvmpipe' not in r['driver'].lower() or r['resolution']!=[w,h]:raise ValueError('wrong environment')
                    records.append(r)
                    atomic(out/'partial.json',records)
    atomic(out/'report.json',records)
    return dict(path=str(out.relative_to(pkg.ROOT)),device='software',runs=len(records),acceptance=False)
