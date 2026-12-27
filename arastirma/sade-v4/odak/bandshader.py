"""Independent display estimate based on axial and orthogonal components."""
from pathlib import Path
import json
import runpy
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'tonalshader.py'))
target,validate=(lib[k]for k in ('target','validate'))
setup="""
    float ss=dot(s,s),tt=dot(t,t),floorB=12./(255.*255.);
    float total=1./(ss+tt+floorB);
    float prod=dot(s,t),bend=prod*total,noise=tt*total,support=ss*total;
    vec3 shear=t-s*(prod/(ss+floorB));
    vec3 hue=s-vec3(((s.r+s.g)+s.b)/3.);
    float fraction=dot(hue,hue)/(ss+floorB);
    vec3 offsetB=x-vec3(((x.r+x.g)+x.b)/3.);
    float spread=dot(offsetB,offsetB);
    float chroma=spread/(spread+324./(255.*255.));
    float same=dot(hue,offsetB)/(ss+spread+floorB);
    float radiusB=ss/(ss+144./(255.*255.));
    float lightB=dot(x,vec3(.25,.5,.25));
    float density=lightB/(lightB+32./255.);
    vec3 tone=vec3(0.);
"""
eq=['s','t','bend*s','shear','noise*s','noise*t','radiusB*s','radiusB*t',
    'density*s','density*t','fraction*s','fraction*t','chroma*s','chroma*t',
    'same*s','same*t','abs(s)','abs(t)','density*abs(s)','radiusB*abs(s)',
    's*clamp(4.*offsetB,-1.,1.)','s*support*support']
config=runpy.run_path(str(D/'bandplan.py'))
for name,row in config['plans'].items():
    anchor=config['groups'][name][0]
    assert row['passed'] and len(row['weights'])==44
    code=setup
    for i,expression in enumerate(eq):
        a,b=row['weights'][2*i:2*i+2]
        if a or b:
            code+=('    { vec3 v='+expression+'; tone+='+str(a)+'*v; tone+=vec3('+
                   str(b)+'*(((v.r+v.g)+v.b)/3.)); }\n')
    if anchor=='free':
        code+='    d=tone;\n'
    else:
        factor=dict(hue='*(1.-fraction)',neutral='*(1.-chroma)').get(anchor,'')
        advance='((s+t)*(.5+bend))' if anchor in ('ray','hue') else '(.5*s)'
        code+='    float wB=(1.-radiusB)*support'+factor+';\n'
        code+='    d=(1.-wB)*tone+wB*'+advance+';\n'
    for suffix in ('clean','fault'):
        text=(target/('relief_'+suffix+'.comp')).read_text()
        start=text.index('    vec3 d=vec3(0.);',text.index('vec3 v4_picture('))+len('    vec3 d=vec3(0.);')
        end=text.index('    if(in_group() && v4_valid && gap<1.)',start)
        assert text[start:end].count('    d+=')==6
        new=text[:start]+code+text[end:]
        assert new[new.index('    if(in_group() && v4_valid && gap<1.)'):]==text[end:]
        validate(new)
        (target/(name+'_'+suffix+'.comp')).write_text(new)
