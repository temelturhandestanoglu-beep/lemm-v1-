"""Freeze a shared-chromaticity projection in the output path, with no new resource access."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
old=runpy.run_path(str(D/'supportshader.py'))
target,validate=old['target'],old['validate']
plan=runpy.run_path(str(D/'lockplan.py'))
bank=old['old']['bank']
setup=old['old']['setup']
restore=old['model']('identity',True)

def tone(weights):
    code=setup
    for j,expr in enumerate(bank['eq']):
        rgb,level=weights[2*j:2*j+2]
        if not (rgb or level):continue
        code+='    { precise vec3 v='+expr+';'
        if rgb:code+=' tone+='+str(rgb)+'*v;'
        if level:code+=' tone+=vec3('+str(level)+'*(((v.r+v.g)+v.b)/3.));'
        code+=' }\n'
    return code

box="""
    precise vec3 capL=min(min(base,1.-base),vec3(14./255.));
    precise vec3 loL=-min(capL,max(vec3(0.),base-.60/255.));
    precise vec3 hiL=min(capL,max(vec3(0.),(1.-base)-.60/255.));
    precise vec3 d=vec3(0.);
    {
    precise vec3 s=base-x,t=b-a;
"""
motion="""
    d=tone;
    }
    if(gap>0.){
"""
apply="""
    precise vec3 requested=clamp((qH-base)+tone,loL,hiL);
    precise vec3 shiftL=requested-d;
    d+=vec3(((shiftL.r+shiftL.g)+shiftL.b)/3.);
    }
"""
project="""
    precise vec3 lL=loL-d,hL=hiL-d;
    precise float leftL=max(lL.r,max(lL.g,lL.b));
    precise float rightL=min(hL.r,min(hL.g,hL.b));
    precise vec3 midL=clamp(vec3(.5*(leftL+rightL)),lL,hL);
    precise float moveL=leftL<=rightL?min(max(0.,leftL),rightL):((midL.r+midL.g)+midL.b)/3.;
    d=clamp(d+vec3(moveL),loL,hiL);
"""
guard="""
    precise vec3 zL=(base+d)*255.;
    precise vec3 cellL=floor(zL);
    precise vec3 kL=cellL+vec3(greaterThanEqual(zL-cellL,vec3(.5)));
    precise vec3 errL=(clamp(zL,kL-.4375,kL+.4375)-zL)/255.;
    precise float wL=min(1.,4080.*v4_abs(d));
    d=clamp(d+wL*errL,loL,hiL);
"""
for name,(mode,extra)in plan['PLAN'].items():
    body=tone(plan['W'][mode])
    for suffix in ('clean','fault'):
        source=(target/('galena_'+suffix+'.comp')).read_text()
        start=source.index('    vec3 s=base-x, t=b-a;',source.index('vec3 v4_picture('))
        mid=source.index('    if(in_group() && v4_valid && gap<1.)',start)
        end=source.index('        d+=vec3(((deltaF.r+deltaF.g)+deltaF.b)/3.);',mid)
        tail=source.index('    if(!in_group()) d*=',end)
        assert source[end:tail].count('d=mix(d,wanted,gap);')==1
        code=source[:start]+box+body+motion+restore+body+apply+source[mid:end]
        code+='        d+=vec3((1.-gap)*(((deltaF.r+deltaF.g)+deltaF.b)/3.));\n    }\n'
        code+=project+(guard if extra else '')+source[tail:]
        validate(code)
        for word in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
            assert code.count(word)==source.count(word)
        (target/(name+'_'+suffix+'.comp')).write_text(code)
