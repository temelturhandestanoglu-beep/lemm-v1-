"""Opt-in native X11 performance run. Never take screenshots of the native display."""
from pathlib import Path
from contextlib import contextmanager
import json
import os
import subprocess as sp
import threading
import time

import game_deps as deps
import installer
from game.proof import performance


def render_nodes():
    return sorted(p.name for p in Path('/dev/dri').glob('renderD*') if os.access(p,os.R_OK|os.W_OK))


def require_native():
    if not os.getenv('DISPLAY') or not render_nodes() or os.getenv('LIBGL_ALWAYS_SOFTWARE','').lower() in ('1','true','yes'):
        raise RuntimeError('Donanım deneyi için erişilebilir DRM render düğümü ve X11 ekranı gerekiyor.')


def config(home,model,route,w,h):
    if route not in (1,2) or (w,h) not in ((1920,1080),(2560,1440)):
        raise ValueError('native performance mode only')
    home=deps.private(home)
    home.mkdir(exist_ok=False,parents=True)
    env=deps.env(deps.ROOT,home)
    env={k:v for k,v in env.items() if not k.startswith('G2_')}
    env.update(G2_MODEL=str(model),G2_CAPTURE='0',G2_TIMING='1',G2_FULL='1',
               G2_ROUTE=str(route),G2_SECONDS='130',G2_MIN='1200',G2_DEADLINE='960',
               G2_WIDTH=str(w),G2_HEIGHT=str(h),SDL_VIDEODRIVER='x11')
    cfg=home/'.neverball'
    cfg.mkdir()
    (cfg/'neverballrc').write_text(f'width {w}\nheight {h}\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
    return env


def counters():
    def text(p):
        try:return p.read_text().strip()
        except OSError:return None
    result={}
    for name in render_nodes():
        node=Path('/sys/class/drm')/name/'device'
        used=text(node/'mem_info_vram_used')
        result[name]=dict(vendor=text(node/'vendor'),device=text(node/'device'),
                power_profile=text(node/'power_dpm_force_performance_level'),
                adapter_vram_bytes=int(used) if used and used.isdigit() else None)
    return result


@contextmanager
def samples():
    data=[]
    stop=threading.Event()
    start=time.monotonic()
    def record():
        data.append([round(time.monotonic()-start,3),counters()])
    def loop():
        while not stop.wait(.5):record()
    record()
    t=threading.Thread(target=loop,daemon=True)
    t.start()
    try:yield data
    finally:
        stop.set()
        t.join()
        record()


def validate(r,w,h,mode):
    renderer=str(r.get('driver') or '').lower()
    if not renderer or any(x in renderer for x in ('llvmpipe','softpipe','swrast','software rasterizer')):
        raise ValueError('Yazılım veya bilinmeyen aygıt')
    c=r['counts']
    if (r['resolution']!=[w,h] or c['missed'] or c['resizes'] or r['errors'] or
            r['steady']['unique']<1000 or r['steady']['seconds']<120 or
            (mode==1 and c['on']) or (mode==2 and (c['on']<1000 or c['off']>1))):
        raise ValueError('Hatalı veya yetersiz donanım koşusu')


def run(out,offline):
    require_native()
    installer.prepare(offline)
    out=deps.private(out)
    out.mkdir(exist_ok=False,parents=True)
    binary=installer.LIVE/'neverball-g2'
    model=installer.LIVE/'fast.g2'
    data=deps.ROOT/'stock/data'
    results={}
    with installer.locked(False):
        package=installer.audit()
        for i,order in enumerate(((1,2),(2,1),(1,2)),1):
            for w,h in ((1920,1080),(2560,1440)):
                for route in order:
                    key=f"{w}-{i}-"+('off' if route==1 else 'on')
                    home=out/key
                    e=config(home,model,route,w,h)
                    with samples() as vram,(home/'run.log').open('xb') as log:
                        sp.run([binary,'-d',data,'-l','map-easy/easy.sol'],env=e,cwd=home,
                               stdout=log,stderr=sp.STDOUT,timeout=1050,check=True)
                    r=performance(home)
                    r.update(files=package['files'],route=route,adapter_samples=vram)
                    (home/'stats.json').write_text(json.dumps(r,indent=2))
                    validate(r,w,h,route)
                    results[key]=dict(renderer=r['driver'],fps=r['steady']['fps'],p99=r['steady']['frame_ms']['p99'])
    return results
