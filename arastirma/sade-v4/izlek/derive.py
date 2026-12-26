"""Dark transfer calibrated on the first tile partition and four synthetic motions."""
import json,runpy
from pathlib import Path
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'tether.py'))
center,emit,edit,cut,line=[g[k] for k in ('center','emit','edit','cut','line')]
coefs=json.loads((D/'evidence/solve.json').read_text())['models']
src=edit(center,'    float change=0.;','    float change=0.;vec3 dv=vec3(0.);')
src=edit(src,'change=v4_abs(now_at(ix).rgb-own_at(ix).rgb);','dv=now_at(ix).rgb-own_at(ix).rgb;change=v4_abs(dv);')
src=cut(src,'    vec3 detail=', '    vec3 safeX=', '')
def candidate(name,key,weight):
    c,h,j,k,f,l,s,t=coefs[key]['rounded']
    extra=f"""
    const vec3 G=vec3(1./3.);
    vec3 signal={c}*a+{j}*b+vec3(dot({h-c}*a+{k-j}*b,G));
    vec3 stepAB=pc.slot==0u?
        {f}*dv+vec3(dot({l-f}*dv,G)):
        {s}*dv+vec3(dot({t-s}*dv,G));
    signal+=stepAB*((1.-age)*(1.-smoothstep(.5/255.,2./255.,change)));
    d=mix(signal,d,daylight);
    d=mix(d,targetD,conf*(1.-daylight)*(1.-age));
"""
    y=edit(src,line,extra)
    if not weight:
        y=cut(y,'    vec3 z=', '    vec3 shortF=', '')
    else:
        y=edit(y,'    vec3 z=a+b+d;','    float spread=max(x.r,max(x.g,x.b))-min(x.r,min(x.g,x.b));\n    vec3 z=a+b+d;')
    emit(name,y)
candidate('photo','photo',False)
candidate('slopefit','phase',False)
candidate('tempo','joint',False)
candidate('weft','joint',True)
