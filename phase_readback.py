"""Score packed B16 readback against independent 1080p scene renders at a supplied phase."""
import json
from pathlib import Path
import sys

import numpy as np

scene, phase, surface = sys.argv[1:]
phase = float(phase)
width, height, step = 1920, 1080, 24
x = np.arange(width)[None, :]
y = np.arange(height)[:, None]
def render(t):
    left = 720 + round(step*t)
    span = 3 if scene == 'thin' else 220
    obj = (x >= left) & (x < left+span) & (y >= 380) & (y < 700)
    bg = 35 + (x//11 + y//13)%2*27
    front = 174 + ((x-left)//7 + y//7)%2*37
    value = np.where(obj, front, bg)
    if scene == 'fast-hud':
        value = np.where(reticle,245,value)
    return value,obj

reticle = ((abs(x-840)<=2)&(abs(y-535)<30))|((abs(x-840)<30)&(abs(y-535)<=2))
truth, obj = render(phase)
first, was = render(0)
last, ends = render(1)
raw = np.fromfile(surface,'<u4').reshape(height,width)
def error(expected):
    return sum(abs(((raw >> shift)&1023).astype(float)*(255/1023)-expected) for shift in [0,10,20])/3
err=error(truth)
zone=(y>=380)&(y<700)&(x>=688)&(x<(779 if scene=='thin' else 997))
target=(was|ends|obj)&~reticle
stats={name:round(float(err[mask].mean()),4) for name,mask in [('moving_zone',zone),('newly_revealed',was&~obj),('object',obj&~reticle),('reticle',reticle)] if mask.any()}
if scene=='thin':
    contrast=np.maximum(0,(((raw&1023).astype(float)*(255/1023))-(35+(x//11+y//13)%2*27)))
    roi=(y>=400)&(y<680)&(x>=705)&(x<=759)
    mass=np.where(roi,contrast,0)
    stats['measured_center']=round(float((x*mass).sum()/mass.sum()),3) if mass.sum()>0 else None
    stats['reference_center']=721+round(phase*step)
stats['closer_endpoint_mae']=round(min(float(abs(first-truth)[target].mean()),float(abs(last-truth)[target].mean())),4)
stats['moving_union_mae']=round(float(err[target].mean()),4)
print('PHASE_SCORE',json.dumps(dict(scene=scene,phase=phase,**stats)))
