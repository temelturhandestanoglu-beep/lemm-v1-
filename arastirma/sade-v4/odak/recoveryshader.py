"""Independent 3.00 temporal correction. Reuse only inputs and bounded stationary estimate."""
import runpy
from pathlib import Path
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'residualshader.py'))
edit,cut,emit,target,validate,g=(lib[k] for k in ('edit','cut','emit','target','validate','g'))
calculation="""
    if(in_group() && v4_energy>=0. && gap<1.){
        uint ix=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
        vec3 u=now_at(ix).rgb-own_at(ix).rgb;
        vec3 curve=min(a*a/max(x,vec3(6./255.)),.5*abs(a));
        vec3 v=pc.slot==0u?a+curve-b:b-a-curve;
        float uu=dot(u,u), vv=dot(v,v);
        const float one=1./(255.*255.), quarter=.25*one;
        float support=uu/(uu+one), agree=max(0.,vv-quarter)/(vv+one);
        float weight=support*agree;
        float k=pc.slot==0u?1.6328125:1.0078125;
        vec3 aligned=u*dot(u,v)/max(uu,(.015625/255.)*(.015625/255.));
        vec3 extra=TERM;
        d+=(1.-clamp(g_new,0.,1.))*extra;
    }
"""
for name,formula in dict(reclaim='k*support*v*agree',settle='k*weight*weight*v',
        hinge='k*support*v*max(vec3(0.),v*v-quarter)/(v*v+one)',
        balance='k*weight*(.5*v+.5*aligned)').items():
    body=cut(g['g']['centre'],'    ridge=mix','    vec3 shortF=',g['calc']+calculation.replace('TERM',formula))
    body=edit(body,'pair_detail(','v4_edge(')
    assert not any(w in body for w in ('pair_','v3','imageLoad','imageStore','barrier('))
    emit(name,lib['guard']+g['helpers']+body)
    for variant in ('clean','fault'):
        path=target/(name+'_'+variant+'.comp')
        s=path.read_text()
        s=edit(s,'float v4_gap=0.;','float v4_gap=0.; float v4_energy=-1.;')
        s=edit(s,'        if (usable) fits =','        if (usable) v4_energy=gg;\n        if (usable) fits =')
        validate(s)
        path.write_text(s)
