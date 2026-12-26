"""Refine the spatial response, preserve the illumination guard from Glide."""
from pathlib import Path
import runpy
s=runpy.run_path(str(Path(__file__).with_name('combined.py')))
temporal,limited,move=s['temporal'],s['limited'],s['move']
def tuned(lo,hi,extra=''):
    gate=f"""
    float edge=v4_abs(mx);
    float keep=1.-smoothstep({lo}./255.,{hi}./255.,edge);
    na*=smoothstep(0.,.25/255.,edge)*keep{extra};
    mx*=keep;
"""
    return limited.replace('    vec3 detail=',gate+'    vec3 detail=')
temporal('broad',move,tuned(20,45))
temporal('taper',move,tuned(8,32))
cut='*(1.-smoothstep(4./255.,20./255.,v4_abs(na)))'
temporal('woven',move,tuned(8,32,cut))
# Test restricting the old A term to the support visible in the current input.
soft='*min(1.,.60*edge/max(v4_abs(na),1.e-7))'
temporal('slope',move,tuned(8,32,soft))
