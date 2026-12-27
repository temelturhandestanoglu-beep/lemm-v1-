"""Compile four independent versions. Inputs, state updates and image reads are unchanged."""
from pathlib import Path
import runpy

D=Path(__file__).resolve().parent
plan=runpy.run_path(str(D/'gapplan.py'))
dest=runpy.run_path(str(D/'nullshader.py'))
target,validate=dest['target'],dest['validate']


def light(parent):
    weights=[w[parent]for w in plan['W']]
    body="""
    float meanX=((x.r+x.g)+x.b)/3.;
    float energyF=dot(f,f);
    vec3 wanted=vec3(0.);
"""
    vectors=('f','abs(f)','f*(meanX/(meanX+32./255.))','f*(energyF/(energyF+36./(255.*255.)))')
    for i,expr in enumerate(vectors):
        a,b=(w[2*i:2*i+2]for w in weights)
        body+=f"""    {{
        vec3 signalF={expr};
        vec2 k=pc.slot==0u?vec2({a[0]},{a[1]}):vec2({b[0]},{b[1]});
        wanted+=k.x*signalF;
        wanted+=vec3(k.y*(((signalF.r+signalF.g)+signalF.b)/3.));
    }}
"""
    return body


inc='        d+=(gain*centre)*clamp(v,min(u,vec3(0.)),max(u,vec3(0.)));'
shared='''        vec3 deltaF=(gain*centre)*clamp(v,min(u,vec3(0.)),max(u,vec3(0.)));
        d+=vec3(((deltaF.r+deltaF.g)+deltaF.b)/3.);'''
for name,(parent,project)in plan['PLAN'].items():
    for suffix in ('clean','fault'):
        source=(target/(parent+'_'+suffix+'.comp')).read_text()
        start=source.index('    vec3 shortF=',source.index('vec3 v4_picture('))
        end=source.index('    d=mix(d,wanted,gap);',start)
        assert source.count(inc)==1 and source[start:end].count('wanted=')==1
        code=source[:start]+light(parent)+source[end:]
        if project:code=code.replace(inc,shared)
        validate(code)
        for word in ('imageLoad(','imageStore(','texelFetch(','barrier(','post(','st_meta('):
            assert source.count(word)==code.count(word)
        (target/(name+'_'+suffix+'.comp')).write_text(code)
