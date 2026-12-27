"""Replace the static response only. Preserve Relief's temporal decision exactly."""
from pathlib import Path
import json
import runpy

D = Path(__file__).resolve().parent
lib = runpy.run_path(str(D/'jointshader.py'))
target,edit,validate = (lib[k] for k in ('target','edit','validate'))
read = lambda n:json.loads((D/'evidence'/(n+'.json')).read_text())['runs']
direct,anchor = read('tonalfit'),read('tonalanchor')
plans = dict(timbre=direct['expanded'][-1],ochre=direct['compact'][-1],
             vellum=anchor['value']['attempts'][-1],agate=anchor['edit']['attempts'][-1])
equations = ['s','t','s*day','t*day','abs(s)','abs(t)','s*(high/(high+12./255.))','h',
             's*cone','s*clamp(relative,-1.,1.)','abs(s)*cone','high*cone','.25*relative',
             '.25*abs(relative)','s*lum','t*(.25*inverseLight)']
prepare = """
    float lum=dot(x,vec3(.25,.5,.25));
    float high=v4_abs(s);
    float inverseLight=1./(lum+.125);
    vec3 cone=clamp((x-vec3(lum))*4.,-1.,1.);
    vec3 relative=s*inverseLight, tone=vec3(0.);
"""
for name,row in plans.items():
    assert row['passed'] and len(row['weights'])==32
    code = prepare
    for i,expression in enumerate(equations):
        a,b = row['weights'][2*i:2*i+2]
        if a or b:
            code += ('    { vec3 v='+expression+'; tone+='+str(a)+'*v; tone+=vec3('+
                     str(b)+'*dot(v,vec3(1./3.))); }\n')
    code += dict(vellum='    d+=day*tone;',agate='    d+=smoothstep(0.,16./255.,high)*tone;').get(name,'    d=tone;')+'\n'
    for suffix in ('clean','fault'):
        text = (target/('relief_'+suffix+'.comp')).read_text()
        start = text.index('    vec3 d=vec3(0.);',text.index('vec3 v4_picture('))+len('    vec3 d=vec3(0.);')
        end = text.index('    if(in_group() && v4_valid && gap<1.)',start)
        old = text[start:end]
        assert old.count('    d+=')==6
        new = text[:start]+(old if name in ('vellum','agate') else '')+code+text[end:]
        assert new[new.index('    if(in_group() && v4_valid && gap<1.)'):]==text[end:]
        validate(new)
        (target/(name+'_'+suffix+'.comp')).write_text(new)
