"""Feed packed 10:10:10:2 test-kit surfaces; score RGB channels independently in 8-bit code-value units."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np

parsed = argparse.ArgumentParser()
parsed.add_argument('action', choices=('make','score','reference'))
parsed.add_argument('--case', required=True)
parsed.add_argument('--dx', type=int, default=0)
parsed.add_argument('--car', type=int, default=0)
parsed.add_argument('--truth',type=Path)
parsed.add_argument('--scale', type=float, default=1)
parsed.add_argument('--out', type=Path)
a = parsed.parse_args()
height, width = 1080, 1920
folder = Path(__file__).resolve().parent
def pack(rgb):
    q = np.rint(rgb[:,:,:3].astype(np.float64)*(1023/255)).astype('<u4')
    return q[:,:,0] | (q[:,:,1]<<10) | (q[:,:,2]<<20) | np.uint32(3<<30)
def unpack(file):
    word = np.fromfile(file,'<u4').reshape(height,width)
    return np.stack([((word>>shift)&1023) for shift in (0,10,20)],axis=-1)*(255./1023)
if a.action == 'reference':
    actual=unpack(a.out)
    reference=unpack('references/timing-1080p-t0.5.bin')
    diff=actual-reference
    print(json.dumps(dict(reference_psnr_db=float(10*np.log10(255**2/np.mean(diff**2))),reference_mae=float(np.mean(abs(diff))))));sys.exit()

is_road=a.case=='road'
script=folder/('driving_scene.py' if is_road else 'ghost_scene.py')
args=['--road',str(a.dx),'--car',str(a.car)] if is_road else ['--case',a.case,'--dx',str(a.dx)]
target=Path('inputs/controlled-road' if is_road else 'inputs/synth-'+a.case)
if a.action=='make':
    subprocess.run([sys.executable,str(script),'make',*args],check=True)
    for name in ('color0','color1','backbuffer0','backbuffer1'):
        path=target/(name+'.bin')
        rgb=np.fromfile(path,np.uint8).reshape(height,width,4)
        pack(rgb).tofile(path)
    for name in ('motion0','motion10'):
        path=target/(name+'.bin')
        if a.scale!=1:
            flow=np.fromfile(path,'<f2')
            (flow*a.scale).astype('<f2').tofile(path)
    sys.exit()
# Use the same scene renderer and scoring masks; extract the reference independently of the generated image.
import contextlib,io,runpy
with tempfile.TemporaryDirectory() as temp:
    sys.argv=[str(script),'score',*args,'--out',str(a.out)]
    with contextlib.redirect_stdout(io.StringIO()):
        scene=runpy.run_path(str(script))
raw=unpack(a.out)
ref=scene['render'](.5)[0] if is_road else scene['frame'](.5)[1]
diff=np.abs(raw-ref[:,:,:3]).mean(2)
if a.truth is not None:
    pack(ref).tofile(a.truth)
def mean(mask):
    return float(diff[mask].mean())
stats={'full':float(diff.mean())}
if is_road:
    for key in ('rear','below','bottom'):stats[key]=mean(scene[key])
else:
    stats['edge']=mean(scene['edge'])
    if a.case=='smoke':
        yy,xx=np.ogrid[:height,:width]
        stats['smoke_layer']=mean((abs(xx-875)<80)&(abs(yy-520)<150))
    if a.case=='thin':stats['thin_object']=mean(scene['objt'])
    if a.case=='fast-hud':stats['reticle']=mean(scene['hud'])
print(json.dumps(dict(case=a.case,dx=a.dx,car=a.car,guide_scale=a.scale,**stats)))
