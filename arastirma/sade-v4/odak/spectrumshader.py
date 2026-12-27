"""Reconstruct both observations once. A feasible shift preserves static channel differences."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
plan=runpy.run_path(str(D/'spectrumplan.py'))
prior=runpy.run_path(str(D/'gapshader.py'))
target,validate=prior['target'],prior['validate']
bank=prior['dest']
setup=bank['setup'].replace('vec3 tone=vec3(0.);','precise vec3 tone=vec3(0.);')
reconstruct="""
    precise vec3 obs=clamp(x+f,0.,1.);
    precise vec3 p1=(1.-gap)*clamp(p,0.,1.)+gap*obs;
    precise vec3 q1=(1.-gap)*base+gap*clamp(obs+f,0.,1.);
    precise vec3 s=q1-x,t=(q1-p1)-(p1-x);
    vec3 darkS=s/(x+q1+6./255.);
    vec3 highS=s/((1.-x)+(1.-q1)+6./255.);
    float neutralS=((s.r+s.g)+s.b)/3.;
    precise float levelS=0.;
"""
core=[bank['eq'][i]for i in (0,6,8,10,12,14,16,18,19,20)]
core+=['s*darkS','abs(s)*darkS','s*highS','abs(s)*highS','neutralS*darkS','neutralS*highS']
common=[bank['eq'][i]for i in (1,2,3,4,5,7,9,11,13,15,17,21)]
protect="""
    vec3 capS=min(min(base,1.-base),vec3(14./255.));
    vec3 loS=-min(capS,max(vec3(0.),base-.60/255.));
    vec3 hiS=min(capS,max(vec3(0.),(1.-base)-.60/255.));
    d=clamp(d,loS,hiS);
    vec3 lS=loS-d,hS=hiS-d;
    d+=vec3(clamp(shiftS,max(lS.r,max(lS.g,lS.b)),min(hS.r,min(hS.g,hS.b))));
"""
def response(w):
    body=reconstruct+setup
    for i,e in enumerate(core):
        c,m=w[2*i:2*i+2]
        body+=f'    {{ vec3 v={e}; tone+={c}*v; levelS+={m}*(((v.r+v.g)+v.b)/3.); }}\n'
    if len(w)==44:
        body+='    precise float otherS=0.;\n'
        for e,m in zip(common,w[32:],strict=True):
            body+=f'    {{ vec3 v={e}; otherS+={m}*(((v.r+v.g)+v.b)/3.); }}\n'
        body+='    levelS+=otherS;\n'
    body+='    precise vec3 d=(q1-base)+(tone+vec3(levelS));\n    float shiftS=0.;\n'
    return body

for name,(n,guard)in plan['PLAN'].items():
    for suffix in ('clean','fault'):
        source=(target/('galena_'+suffix+'.comp')).read_text()
        start=source.index('    vec3 s=base-x, t=b-a;',source.index('vec3 v4_picture('))
        mid=source.index('    if(in_group() && v4_valid && gap<1.)',start)
        end=source.index('        d+=vec3(((deltaF.r+deltaF.g)+deltaF.b)/3.);',mid)
        tail=source.index('    if(!in_group()) d*=',end)
        assert source[end:tail].count('d=mix(d,wanted,gap);')==1
        code=source[:start]+response(plan['W'][n])+source[mid:end]
        code+='        shiftS=(1.-gap)*(((deltaF.r+deltaF.g)+deltaF.b)/3.);\n    }\n'
        code+=(protect if guard else '    d+=vec3(shiftS);\n')+source[tail:]
        validate(code)
        for t in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
            assert code.count(t)==source.count(t)
        (target/(name+'_'+suffix+'.comp')).write_text(code)
