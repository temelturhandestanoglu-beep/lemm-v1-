"""Dark detail from colour differences, no dependence on the previous displayed image."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('make.py')))
emit,floor,light=[g[k]for k in ('emit','floor','light')]
def detail(lo='3.25',hi='9.',cap=False):
    support='''    float c=1.-smoothstep(4./255.,20./255.,v4_abs(mx));
    na*=c; mx*=c;''' if cap else ''
    return f"""
    vec3 na=n-a, mx=m-x;
{support}
    vec3 dc=.20*a+.35*na+.15*mx+vec3(dot(.125*a+.25*b-.125*na-.15*mx,vec3(1./3.)));
    float spread=max(x.r,max(x.g,x.b))-min(x.r,min(x.g,x.b));
    float w=(1.-daylight)*smoothstep({lo}/255.,{hi}/255.,spread);
    d=mix(d,dc,w);
"""
emit('spread',floor+detail()+light,14)
emit('fade',floor+detail('1.5','12.')+light,14)
emit('bound',floor+detail(cap=True)+light,14)
