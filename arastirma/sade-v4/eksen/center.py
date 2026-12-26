"""The two fits use exactly six shared RGB parameters. The two additional probes limit the colour residual."""
from pathlib import Path
import runpy,json
D=Path(__file__).resolve().parent
s=runpy.run_path(str(D/'shader.py'))
lib=s['lib']
t=lib['s']
add,floor,ratio,joint,apply,light=[t[k]for k in ('add','floor','ratio','joint','apply','light')]
move=s['move']
limited=s['limited']
coeff=json.loads((D/'evidence/fit.json').read_text())['rounded']
def response(i):
    p,r,a,b,c,d=[pair[i]for pair in coeff]
    # Split each term into a shared-channel mean and a zero-mean vector.
    return f'({p}*x+({a}*a)+{c}*b)+vec3(dot(({r-p}*x)+({b-a}*a)+({d-c}*b),vec3(1./3.)))'
def create(name,equation,late='',early=''):
    pre=limited[:limited.index('    vec3 na=')]
    end=limited[limited.index('    detail*='):]
    add(name,floor+pre+early+'    vec3 detail='+equation+';\n'+end+ratio+joint+move+apply+late+light)
def reduce_colour(strength):
    return """
    vec3 z=a+b+d;
    vec3 h=z-vec3(dot(z,vec3(1./3.)));
    d-=(1.-daylight)*("""+strength+""")*h;
"""
create('direct',response(0))
create('replica',response(1))
create('softcap',response(1),reduce_colour('.45*smoothstep(3./255.,10./255.,v4_abs(h))'))
create('flatcap','vec3(0.)',reduce_colour('.25'))
