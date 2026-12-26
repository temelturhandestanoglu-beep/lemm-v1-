"""Follow-up to four numerical counterexamples. Keep Layer and Bridge as controls."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('fourth.py')))
emit,floor,limited,ratio,guard,apply,light,comp=[g[k]for k in ('emit','floor','limited','ratio','guard','apply','light','comp')]
old=emit.__globals__['finish']
# Compare the two observed, raw increments, before the screen limiter and colour transform.
joint="""
    float change=0.;
    if(in_group()){
        uint ix=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
        change=v4_abs(now_at(ix).rgb-own_at(ix).rgb);
    }
    conf*=smoothstep(.5/255.,2./255.,change);
"""
head=old[:old.index('    vec3 bound=')]
tail=old[old.index('\n}',old.index('return base+s*d;')):]
# Allow 0.75 codes of component clipping. Do not let an unchanged channel close off all three.
emit.__globals__['finish']=head+"""
    room=max(room-vec3(.60/255.),vec3(0.));
    vec3 bound=min(room+vec3(.75/255.),vec3(LIMIT/255.))/max(abs(d),vec3(1.e-7));
    float s=min(1.,min(bound.r,min(bound.g,bound.b)));
    return base+sign(d)*min(s*abs(d),room);"""+tail
fix=comp.replace('9.5*sh*shortF*shortF','9.5*sh*shortF*shortF/(1.+19.*max(-shortF,vec3(0.)))')
assert fix!=comp
block=floor+limited+ratio+joint+apply
emit('guarded',block+light,14)
emit('signedfix',block+fix,14)
emit.__globals__['finish']=old
