"""Recover the missing response from the observed difference. No display input."""
from pathlib import Path
import sys,json,runpy
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'echoshader.py'))
target,edit,cut,emit,validate=(g[k] for k in ('target','edit','cut','emit','validate'))
weights=json.loads((D/'evidence/residualweights.json').read_text())['weights']
# Outside a workgroup, use a symmetric axial range rather than a maximum/minimum test.
# Four colour fetches. No history samples are added.
guard="""
float v4_edge(ivec2 at,vec3 x){
    ivec2 mx=ivec2(pc.size)-1;
    vec3 y=vec3(.2126,.7152,.0722);
    vec3 l=pair_source(clamp(at-ivec2(1,0),ivec2(0),mx));
    vec3 r=pair_source(clamp(at+ivec2(1,0),ivec2(0),mx));
    vec3 u=pair_source(clamp(at-ivec2(0,1),ivec2(0),mx));
    vec3 v=pair_source(clamp(at+ivec2(0,1),ivec2(0),mx));
    float h=abs(dot(x-.5*(l+r),y)), k=abs(dot(x-.5*(u+v),y));
    return 1.-.65*smoothstep(.05,.18,max(h,k));
}
"""
calculation="""
    if(in_group() && v4_energy>=0. && gap<1.){
        uint ix=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
        vec3 u=now_at(ix).rgb-own_at(ix).rgb, m=pc.slot==0u?a-b:b-a;
        float uu=dot(u,u), mm=dot(m,m);
        float same=dot(u,m)/(uu+mm+1./(255.*255.));
        float supported=uu/(uu+1./(255.*255.));
        const vec3 grey=vec3(1./3.);
        vec3 z;
        if(pc.slot==0u){
            z=FIRST;
        } else {
            z=SECOND;
        }
        d+=(1.-clamp(g_new,0.,1.))*z;
    }
"""
def expression(weights):
    terms=[]
    for f,(c,h) in zip(['u','(m*supported)','(u*same)','(m*same)'],weights,strict=True):
        if c:terms.append(f'({c}*{f})')
        if h:terms.append(f'vec3({h}*dot({f},grey))')
    return '+'.join(terms)
for name,(a,b) in weights.items():
    correction=calculation.replace('FIRST',expression(a)).replace('SECOND',expression(b))
    body=cut(g['g']['centre'],'    ridge=mix','    vec3 shortF=',g['calc']+correction)
    body=edit(body,'pair_detail(','v4_edge(')
    assert not any(w in body for w in ('pair_','v3','imageLoad','imageStore','barrier('))
    emit(name,guard+g['helpers']+body)
    for variant in ('clean','fault'):
        path=target/(name+'_'+variant+'.comp')
        s=path.read_text()
        s=edit(s,'float v4_gap=0.;','float v4_gap=0.; float v4_energy=-1.;')
        s=edit(s,'        if (usable) fits =','        if (usable) v4_energy=gg;\n        if (usable) fits =')
        validate(s)
        path.write_text(s)
