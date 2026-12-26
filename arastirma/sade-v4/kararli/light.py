"""Avoid history without usable support, using only the same-frame estimate in the high pass."""
from pathlib import Path
import runpy
t=runpy.run_path(str(Path(__file__).with_name('texture.py')))
m=t['m']
emit,regular,once,gate=[m[k] for k in ('emit','regular','once','gate')]
prefix,mixdark=[t[k] for k in ('prefix','mixdark')]
uniform=gate("smoothstep(5./255.,14./255.,spread)")+m['body'].split('    vec3 bright=')[0]
transient="""
    vec3 dc=clamp(.25*sa+.32*sb,vec3(-1.75/255.),vec3(1.75/255.));
    vec3 bright=dc+db+.125*da;
    vec3 sameFrame=pc.slot==0u?n-a:m-b;
    float k2=k*k;
    vec3 d=mix(mix(dark,bright,k)+l_missing*DETAIL*1.25*sameFrame,.55*f,l_missing*k2*k2);
    return clamp(pc.strength_delta*d,-cap,cap);
"""
emit('pulse',regular+uniform+once(transient,'DETAIL','h'))
texture=prefix(regular)+mixdark+'    vec3 dark=textureWeight*darkResponse;\n'
noDetail=once(transient,"+l_missing*DETAIL*1.25*sameFrame","")
emit('beam',texture+noDetail)
# Deliberately share the same limiting cost as pulse, but keep more local detail from A.
arc=once(transient,".25*sa+.32*sb",".375*sa+.1875*sb").replace("1.75/255.","1.9375/255.")
arc=once(arc,"+db+.125*da","+.5*db+.5*da")
emit('arc',texture+once(arc,"DETAIL*1.25","textureWeight*.5"))
