"""Bound each B neighbour before forming the detail. Use no additional image samples."""
import runpy
from pathlib import Path
g=runpy.run_path(str(Path(__file__).with_name('make.py')))
head,emit,limit,guard,tone,finish,once=[g[k] for k in ('head','emit','limit','guard','tone','finish','once')]
pre=head.split('    kb_pair(c-1u,n,m);')[0]+"""
    vec3 r,s,t;
    kb_pair(c-1u,n,m);
    kb_pair(c+1u,v,r);n+=v;
    kb_pair(line_at(y-1)+x,v,s);n+=v;
    kb_pair(line_at(y+1)+x,v,t);n+=v;
    n*=.25;
"""
tone=once(tone,'(m-b)','crossB')
for num in (2,1):
    bounded="""
    const vec3 k=vec3(NUM./255.);
    vec3 crossB=.25*(clamp(m-b,-k,k)+clamp(r-b,-k,k)+clamp(s-b,-k,k)+clamp(t-b,-k,k));
""".replace('NUM',str(num))
    emit('clip'+str(num),pre+bounded+limit+guard+tone+finish)
# Midpoint between the middle order statistics. For 3 equal samples a single outlier has zero weight.
median="""
    vec3 lo=max(min(m,r),min(s,t));
    vec3 hi=min(max(m,r),max(s,t));
    vec3 crossB=.5*(lo+hi)-b;
"""
emit('clipsoft',pre+median+limit+guard+tone+finish)
