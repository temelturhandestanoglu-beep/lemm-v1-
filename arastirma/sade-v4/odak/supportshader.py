"""Generate four paired display kernels without changing any history access."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
plan=runpy.run_path(str(D/'supportplan.py'))
old=runpy.run_path(str(D/'spectrumshader.py'))
target,validate=old['target'],old['validate']


def model(how,robust):
    expr="""
    precise vec3 pH=clamp(p,0.,1.),qH=base;
    if(gap>0.){
        precise vec3 predicted=f;
"""
    if how=='learned':
        expr+="""
        predicted=vec3(0.);
        float meanH=((x.r+x.g)+x.b)/3.;
        float energyH=dot(f,f);
"""
        signals=('f','abs(f)','f*(meanH/(meanH+32./255.))','f*(energyH/(energyH+36./(255.*255.)))')
        for i,v in enumerate(signals):
            a,b=(w[2*i:2*i+2]for w in plan['W'])
            expr+=f"""        {{
            vec3 v={v};
            vec2 k=pc.slot==0u?vec2({a[0]},{a[1]}):vec2({b[0]},{b[1]});
            predicted+=k.x*v;
            predicted+=vec3(k.y*(((v.r+v.g)+v.b)/3.));
        }}
"""
    expr+='        precise vec3 offsetH=gap*(predicted-.6*f);\n'
    if robust:
        a,b=(v[how]for v in plan['VAR'])
        expr+=f"""        vec3 otherH=pc.slot==0u?b:a;
        vec2 scaleH=pc.slot==0u?vec2({3.*(a[0]+.25)/255.**2},{a[1]}):vec2({3.*(b[0]+.25)/255.**2},{b[1]});
        vec3 errorH=(otherH-(.6*gap)*f)-(1.-gap)*predicted;
        float sqH=dot(errorH,errorH),varH=scaleH.x+scaleH.y*dot(f,f);
        offsetH-=((4.*gap)*(1.-gap))*(sqH/(sqH+varH))*errorH;
"""
    return expr+"""        if(pc.slot==0u){
            qH+=clamp(offsetH,-base,1.-base);
        }else{
            offsetH=clamp(offsetH,max(-pH,-base),min(1.-pH,1.-base));
            pH+=offsetH;
            qH+=offsetH;
        }
    }
    precise vec3 s=qH-x,t=(qH-pH)-(pH-x);
"""


for name,(how,robust)in plan['PLAN'].items():
    for suffix in ('clean','fault'):
        source=(target/('galena_'+suffix+'.comp')).read_text()
        start=source.index('    vec3 s=base-x, t=b-a;',source.index('vec3 v4_picture('))
        first=source.index('    float ss=dot(s,s)',start)
        stop=source.index('    d=tone;',first)
        mid=source.index('    if(in_group() && v4_valid && gap<1.)',stop)
        end=source.index('        d+=vec3(((deltaF.r+deltaF.g)+deltaF.b)/3.);',mid)
        tail=source.index('    if(!in_group()) d*=',end)
        assert source[end:tail].count('d=mix(d,wanted,gap);')==1
        code=source[:start]+model(how,robust)+source[first:stop]
        code+='    precise vec3 d=(qH-base)+tone;\n    float shiftS=0.;\n'+source[mid:end]
        code+='        shiftS=(1.-gap)*(((deltaF.r+deltaF.g)+deltaF.b)/3.);\n    }\n'
        code+=old['protect']+source[tail:]
        validate(code)
        for t in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
            assert code.count(t)==source.count(t)
        (target/(name+'_'+suffix+'.comp')).write_text(code)
