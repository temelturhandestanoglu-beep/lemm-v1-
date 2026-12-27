"""Preserve the shared history path and compile each transport independently."""
from pathlib import Path
import json
import runpy

D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'tonalshader.py'))
target,validate,equations,prepare=(lib[k] for k in ('target','validate','equations','prepare'))
trials=json.loads((D/'evidence/agreementfit.json').read_text())['trials']['meet']
groups={'drift':('drift','initial'),'traverse':('transport','initial'),
        'axial':('axial','initial'),'margin':('drift','reserve')}
signal="""
    float aa=dot(a,a),bb=dot(b,b),epsFlow=4./(255.*255.);
    float corr=1.-min(1.,dot(t,t)/(aa+bb+1./(255.*255.)));
    float support=(1.-smoothstep(18./255.,72./255.,lum))*(1.-smoothstep(3./255.,14./255.,sqrt(.5*(aa+bb))));
    float evidence=corr*support;
    vec3 advance=b;
"""
for name,(key,mode) in groups.items():
    row=trials[key][mode][-1]
    assert row['passed'] and len(row['weights'])==32
    code=prepare
    for i,expression in enumerate(equations):
        a,b=row['weights'][2*i:2*i+2]
        if a or b:
            code+=('    { vec3 v='+expression+'; tone+='+str(a)+'*v; tone+=vec3('+
                   str(b)+'*(((v.r+v.g)+v.b)/3.)); }\n')
    code+=signal
    if name=='traverse':
        code+='    vec3 df=clamp(dot(a,b)/(aa+epsFlow),0.,1.5)*t; advance+=df*min(1.,.5*sqrt(bb/(dot(df,df)+epsFlow)));\n'
    if name=='axial':
        code+='    advance*=1.+clamp(dot(a,t)/(aa+epsFlow),-.5,.5);\n'
    code+='    d=(1.-evidence)*tone+evidence*advance;\n'
    for suffix in ('clean','fault'):
        text=(target/('relief_'+suffix+'.comp')).read_text()
        start=text.index('    vec3 d=vec3(0.);',text.index('vec3 v4_picture('))+len('    vec3 d=vec3(0.);')
        end=text.index('    if(in_group() && v4_valid && gap<1.)',start)
        assert text[start:end].count('    d+=')==6
        new=text[:start]+code+text[end:]
        assert new[new.index('    if(in_group() && v4_valid && gap<1.)'):]==text[end:]
        validate(new)
        (target/(name+'_'+suffix+'.comp')).write_text(new)
