"""Reuse the diagonal samples of the current group. No extra texture or shared-memory reads."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
u=runpy.run_path(str(D/'derive.py'))
g=u['g']
cut,edit,emit=[u[k] for k in ('cut','edit','emit')]
target=g['g']['target']
validate=g['g']['validate']
line=u['line']
src=u['src']
sign="""
    float motionWeight=0.;
    if(in_group()){
        vec2 shift=abs(g_moves*pc.mscale);
        motionWeight=valid_move(shift)?smoothstep(.05,.5,max(shift.x,shift.y)):0.;
    }
    vec3 fieldDelta=-1.25*v4_mean-.25*dv;
    float align=dot(dv,fieldDelta)/max(dot(dv,dv),(.015625/255.)*(.015625/255.));
    float agree=smoothstep(.125,.75,align);
    float linked=max(agree,motionWeight);
"""
def make(name,b):
    emit(name,b)
    for suffix in ('clean','fault'):
        p=target/(name+'_'+suffix+'.comp')
        code=p.read_text()
        code=edit(code,'float v4_gap=0.;','float v4_gap=0.; vec3 v4_mean=vec3(0.);')
        code=edit(code,'        if (usable) fits =','        v4_mean=gap;\n        if (usable) fits =')
        validate(code)
        p.write_text(code)
pulse=edit(g['center'],'    float change=0.;','    float change=0.;vec3 dv=vec3(0.);')
pulse=edit(pulse,'change=v4_abs(now_at(ix).rgb-own_at(ix).rgb);','dv=now_at(ix).rgb-own_at(ix).rgb;change=v4_abs(dv);')
make('pulse',edit(pulse,line,sign+g['residual']+'    d=mix(d,targetD,conf*(1.-daylight)*(1.-age)*linked);'))
c,h,j,k,f,l,s,t=u['coefs']['joint']['rounded']
def corrected(label,extra='',weight='linked'):
    direct=f"""
    const vec3 G=vec3(1./3.);
    vec3 signal={c}*a+{j}*b+vec3(dot({h-c}*a+{k-j}*b,G));
    vec3 stepAB=pc.slot==0u?
        {f}*dv+vec3(dot({l-f}*dv,G)):
        {s}*dv+vec3(dot({t-s}*dv,G));
    {extra}
    signal+=stepAB*((1.-age)*(1.-smoothstep(.5/255.,2./255.,change)))*{weight};
    d=mix(signal,d,daylight);
    d=mix(d,targetD,conf*(1.-daylight)*(1.-age)*linked);
"""
    b=edit(src,line,sign+direct)
    make(label,cut(b,'    vec3 z=', '    vec3 shortF=', ''))
corrected('ripple')
corrected('bank','vec3 miss=a*(1.+.4*a/max(x,vec3(6./255.)))-b;signal+=.5*clamp(miss,vec3(-1.5/255.),vec3(1.5/255.));')
corrected('wake',weight='max(agree,smoothstep(.015,.1,motionWeight))')
