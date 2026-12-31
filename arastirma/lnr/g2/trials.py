"""Private X11 runs. Raw captures stay under .work. No user desktop capture."""
from pathlib import Path
import json,subprocess as sp,hashlib,os,time
import game_deps as deps
from game.proof import performance,confirm
def hashfile(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(binary,model,home,route=3,size=(320,180),seconds=4,minimum=0,level='map-easy/easy',
        sdk=deps.ROOT,data=None,private_display=None,capture=None,deadline=None,key='F3'):
    home=deps.private(home)
    home.mkdir(parents=True,exist_ok=False)
    local=deps.env(sdk,home)
    for k in [k for k in local if k.startswith('G2_')]:local.pop(k)
    if private_display:
        for k in ('DISPLAY','XAUTHORITY','SDL_VIDEODRIVER','LIBGL_ALWAYS_SOFTWARE','LP_NUM_THREADS'):
            local[k]=private_display[k]
        local['G2_PRIVATE_XVFB']='1'
    if route and not private_display:raise RuntimeError('automatic inputs require dedicated Xvfb')
    w,h=size
    if capture is None:capture=route==3
    if capture and w*h>1280*720:raise ValueError('diagnostics only at small size')
    deadline=deadline or max(seconds*3+100,minimum*.7+120)
    local.update(G2_FULL=str(int(minimum>=1120 and route in (1,2))),G2_MODEL=str(model.resolve()),G2_ROUTE=str(route),G2_SECONDS=str(seconds),
                 G2_TIMING=str(int(route in (1,2))),G2_MIN=str(minimum),G2_KEY=key,
                 G2_WIDTH=str(w),G2_HEIGHT=str(h),G2_CAPTURE=str(int(capture)),G2_DEADLINE=str(int(deadline)))
    cfg=home/'.neverball'
    cfg.mkdir()
    (cfg/'neverballrc').write_text(f'width {w}\nheight {h}\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    command=[binary.resolve(),'-d',(data or sdk/'stock/data').resolve(),'-l',level+'.sol']
    meta=dict(route=route,level=level,seconds=seconds,minimum=minimum,width=w,height=h,key=key,model=hashfile(model) if model.is_file() else None,
              binary=hashfile(binary),capture=capture,utc=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime()))
    (home/'run.json').write_text(json.dumps(meta,indent=2))
    with (home/'run.log').open('xb') as log:
        sp.run(command,env=local,cwd=home,stdout=log,stderr=sp.STDOUT,check=True,timeout=deadline+90 if route else None)
    if route:
        result=performance(home)
        result['run']=meta
        (home/'stats.json').write_text(json.dumps(result,indent=2))
        print(home.name,result['counts'],result['steady']['fps'],flush=True)
        return result
def batch(binary,model,out,sizes,seconds=130,minimum=1200,pairs=3,sdk=deps.ROOT):
    out=deps.private(out)
    out.mkdir(parents=True,exist_ok=False)
    with deps.display(deps.env(sdk,out/'server'),out/'xvfb',max(w for w,h in sizes),max(h for w,h in sizes)) as display:
        for repeat,order in enumerate(((1,2),(2,1),(1,2))[:pairs]):
            for size in sizes:
                for route in order:
                    name=f'{size[0]}-{repeat+1}-'+('on' if route==2 else 'off')
                    r=run(binary,model,out/name,route,size,seconds,minimum,private_display=display)
                    if r['errors'] or r['counts']['missed'] or (route==2 and not r['counts']['on']):
                        raise RuntimeError('failed trial '+name)
