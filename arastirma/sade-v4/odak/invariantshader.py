"""Only x and clamped q determine the grouped 3.00 output."""
import runpy,json
from pathlib import Path
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'residualshader.py'))
g=lib['g']['g']
emit,cut,edit=(g[k]for k in ('emit','cut','edit'))
weights=json.loads((D/'evidence/invariantweights.json').read_text())
shared="""
    vec3 s=base-x;
    float daylight=smoothstep(28./255.,64./255.,dot(x,vec3(.25,.50,.25)));
    float day=smoothstep(24./255.,72./255.,dot(x,vec3(.25,.5,.25)));
    float power=dot(s,s);
    float energy=power/(power+.0625*.0625);
    vec3 c=min(s*s/max(x,vec3(6./255.)),.5*abs(s));
    float ms=dot(s,vec3(1./3.)),mc=dot(c,vec3(1./3.));
    vec3 d=vec3(0.);
"""
for name,weights in weights.items():
    body=shared
    for i,(v,w)in enumerate([('s','1.'),('s','day'),('s','energy'),('s','energy*day'),('c','1.'),('c','day')]):
        a,b=weights[2*i:2*i+2]
        if a or b:body+=f'    d+={w}*({a}*{v}+vec3({b}*m{v}));\n'
    src=cut(g['centre'],'    vec3 a=','    if(!in_group())',body)
    src=edit(src,'pair_detail(','v4_edge(')
    for word in ('v4_gap','pc.slot','g_new','clamp(p,','own_at','now_at','pair_','imageLoad','imageStore'):
        assert word not in src,word
    emit(name,lib['guard']+src)
