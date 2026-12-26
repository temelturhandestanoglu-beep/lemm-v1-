"""Emit quantized coefficients for the grouped centre and the non-group line guard."""
import runpy, json
from pathlib import Path
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'shader.py'))
centre,emit,cut,edit=(g[k] for k in ('centre','emit','cut','edit'))
centre=edit(centre,'    d*=pc.strength_delta;', '''    if(!in_group()) d*=mix(1.,pair_detail(ivec2(gl_GlobalInvocationID.xy),x),daylight);
    d*=pc.strength_delta;''')
code="""
    float day=smoothstep(24./255.,72./255.,dot(x,vec3(.25,.5,.25)));
    float noise=dot(b-a,b-a)/(12./(255.*255.)+dot(a,a)+dot(b,b));
    float ma=dot(a,vec3(1./3.)),mb=dot(b,vec3(1./3.));
    vec3 d=vec3(0.);
"""
weights=json.loads((D/'evidence/weights.json').read_text())
for name,rec in weights.items():
    body=code
    for w,(p0,p1,p2,p3) in zip(('1.','day','noise','day*noise'),rec['coef']):
        body+=f'    d+={w}*({p0}*a+{p2}*b+vec3({p1}*ma+{p3}*mb));\n'
    emit(name,cut(centre,'    ridge=mix','    vec3 shortF=',body))
