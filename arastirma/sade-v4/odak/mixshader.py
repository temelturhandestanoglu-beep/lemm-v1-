"""Pin the fourth group's centre equation before checking novel backgrounds."""
import runpy, sys
from pathlib import Path
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'gradshader.py'))
original=(Path(sys.argv[1])/'grad_clean.comp').read_text()
body=original[original.index('vec3 v4_picture('):original.index('// END_PICTURE')]
code="""
    vec3 curve=min(a*a/max(x,vec3(6./255.)),.5*abs(a));
    vec3 err=a+.4*curve-b;
    float spread=max(x.r,max(x.g,x.b))-min(x.r,min(x.g,x.b));
    float blend=max(smoothstep(12./255.,24./255.,spread),
                    smoothstep(28./255.,52./255.,dot(x,vec3(.25,.50,.25))));
"""
for name,k in (('arc',.5),('bow',.625),('span',.75),('impulse',None)):
    if k is None:
        residual="""
    vec3 u=clamp(err,vec3(-1.5/255.),vec3(1.5/255.));
    vec3 dark=.5*u-.25*vec3(dot(u,vec3(1./3.)));
"""
    else:
        residual=f"""
    vec3 dark=.275*a+{k}*clamp(err,vec3(-3./255.),vec3(3./255.));
    vec3 update=a+b+dark;
    dark-=.4375*(update-vec3(dot(update,vec3(1./3.))));
"""
    tag='    vec3 shortF='
    assert body.count(tag)==1
    g['g']['emit'](name,body.replace(tag,code+residual+'    d=mix(dark,d,blend);\n'+tag))
