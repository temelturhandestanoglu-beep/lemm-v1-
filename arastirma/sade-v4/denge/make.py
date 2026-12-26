"""Prepare only temporary Sade display shaders on top of the pinned V3."""
import runpy,sys
from pathlib import Path
d=Path(__file__).resolve().parent
g=runpy.run_path(str(d.parent/'isik/third.py'))
emit,head,limit,once=[g[k] for k in ('emit','head','limit','once')]
guard=g['g']['guard']
lean=g['g']['lean']
# A/B left unmodified. Guard only the local DC level; retain the existing colour-detail support.
tone="""
    vec3 detailA=support*(n-a), detailB=support*(m-b);
    vec3 dark=light*(.10*sa+.48*sb)+1.4*detailB+.25*detailA;
    vec3 bright=.25*sa+.1875*sb+detailB+.125*detailA;
    vec3 d=mix(dark,bright,smoothstep(.12,.24,y0));
"""
finish="""
    d=mix(d,.55*f,l_missing*light);
    return clamp(pc.strength_delta*d,-cap,cap);
"""
emit('split',head+limit+guard+tone+finish)
# Tighter DC ramp: keep the flat floor; recover more shadow chroma.
narrow=once(guard,'.030,.080,spread','4./255.,12./255.,spread')
emit('band',head+limit+narrow+tone+finish)
# Start from lean, replace only its missing-support adjustment with repair's, modulated by light.
emit('leanfix',lean+limit+guard+"""
    vec3 d=light*(-.125*sa+.72*sb)+1.5*support*(m-b);
"""+finish)
