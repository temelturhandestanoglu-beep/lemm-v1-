"""Use g_new and the displayed pair to infer the missing phase. No extra images."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'recoveryshader.py'))
target,edit,validate=(g[k]for k in ('target','edit','validate'))
logic="""
    if(in_group() && gap<1.){
        float t=clamp(g_new,0.,1.);
        vec3 curve=min(a*a/max(x,vec3(6./255.)),.5*abs(a));
        vec3 v=pc.slot==0u?a+curve-b:b-a-curve;
        const float one=1./(255.*255.), quarter=.25*one;
        float k=pc.slot==0u?1.6328125:1.0078125;
        vec3 extra=vec3(0.);
        if(v4_energy>=0. && t<1.){
            uint ix=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
            vec3 u=now_at(ix).rgb-own_at(ix).rgb;
            float uu=dot(u,u), vv=dot(v,v);
            float weight=(uu/(uu+one))*(max(0.,vv-quarter)/(vv+one));
            extra=(1.-t)*(k*weight*weight*v);
        }
        if(t>0.){
            FORMULA
            extra+=t*stepD;
        }
        d+=extra;
    }
"""
forms=dict(joint='vec3 stepD=k*v;',radial='vec3 stepD=k*(f*dot(v,f)/(dot(f,f)+one));',
           collar='vec3 stepD=clamp(k*v,-abs(f),abs(f));',
           rebuild="""vec3 firstGuess=clamp(clamp(p,0.,1.)+(pc.slot==0u?vec3(0.):v),0.,1.);
            vec3 bothGuess=clamp(firstGuess+(pc.slot==0u?b+v:b),0.,1.);
            vec3 stepD=bothGuess-base+(v4_settled(firstGuess-x,bothGuess-firstGuess,day)-d);""")
for tag in ('clean','fault'):
    old=(target/('settle_'+tag+'.comp')).read_text()
    before=g['calculation'].replace('TERM','k*weight*weight*v')
    for name,formula in forms.items():
        part=logic.replace('FORMULA',formula)
        assert not any(k in part for k in ('image','texelFetch','texture','barrier','pair_','v3','post('))
        src=edit(old,before,part)
        validate(src)
        (target/(name+'_'+tag+'.comp')).write_text(src)
