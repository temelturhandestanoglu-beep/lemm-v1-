"""Compare a fixed second-pass threshold with one relaxed by the existing motion sample."""
from pathlib import Path
import runpy
s=runpy.run_path(str(Path(__file__).with_name('temporal.py')))
temporal,bwin,limited=s['temporal'],s['bwin'],s['limited']
wide=bwin.replace('.75/255.,3.','2.5/255.,4.')
move="""
    if(pc.slot!=0u && in_group()){
        vec2 mv=abs(g_moves*pc.mscale);
        float moving=valid_move(mv)?smoothstep(.05,.5,max(mv.x,mv.y)):0.;
        conf*=mix(smoothstep(2.5/255.,4./255.,v4_abs(b-bb)),1.,moving);
    }
"""
gate="""
    float e=v4_abs(mx);
    float keep=1.-smoothstep(5./255.,12./255.,e);
    na*=keep*smoothstep(.5/255.,3./255.,e);
    mx*=keep;
"""
band=limited.replace('    vec3 detail=',gate+'    vec3 detail=')
assert wide!=bwin and band!=limited
temporal('bwide',wide)
temporal('glide',move)
temporal('bandpass','',band)
temporal('linked',move,band)
