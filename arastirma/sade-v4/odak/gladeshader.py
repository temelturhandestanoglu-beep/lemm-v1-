"""Emit four 3.00-only colour curves. The fresh innovation uses existing shader state."""
import runpy
from pathlib import Path
from types import FunctionType
D=Path(__file__).resolve().parent
grove=runpy.run_path(str(D/'groveshader.py'))
plan=runpy.run_path(str(D/'gladeplan.py'))
prior=grove['prior']
target=grove['target']

def tone(key,second):
    w=plan['W'][key]
    fn=grove['tone']
    body=FunctionType(fn.__code__,dict(fn.__globals__,plan={'W':{16:[*w[:16],0.]}}))(16,second)
    s=body[:body.index('    precise vec3 tone=')]
    avg=grove['avg']
    s+=f"""
    precise vec3 uJ=ag-vec3({avg("ag")}),vJ=bg-vec3({avg("bg")});
    precise vec3 sJ=uJ+vJ,tJ=vJ-uJ;
    precise float gJ=1.-(3./255.)/max(min(v4_abs(ag),v4_abs(bg)),3./255.);
    precise float zJ=dot(sJ,sJ)/(dot(sJ,sJ)+dot(tJ,tJ)+{12./255.**2});
    precise vec3 chromaJ=vec3(0.);
"""
    if len(w)==22:
        s+=f'    precise float wJ=(dot(ag,ag)-dot(bg,bg))/(dot(ag,ag)+dot(bg,bg)+{12./255.**2});\n'
    terms=[f'({k}*{z})' for k in ('gJ','(gJ*zJ)','(gJ*wJ)') for z in ('sJ','tJ')]
    for a,k in zip(w[16:],terms[:len(w)-16],strict=True):
        s+=f'    chromaJ+={a}*{k};\n'
    return s+'    precise vec3 tone=vec3(greyG)+chromaJ;\n'

def candidate(source,key,fresh):
    start=source.index(prior['box'],source.index('vec3 v4_picture('))
    end=source.index('    if(in_group() && v4_valid && gap<1.)',start)
    restore=prior['restore']
    motion=prior['motion']
    if fresh:
        cond='if(gap>0. || (!v4_valid && g_new>0.)){'
        first='    if(gap>0.){'
        assert motion.count(first)==restore.count(first)==1
        motion=motion.replace(first,'    precise float addedC=0.;\n    '+cond)
        restore=restore.replace(first,'    '+cond)
        point='        if(pc.slot==0u){'
        assert restore.count(point)==1
        restore=restore.replace(point,"""
        precise float energyF=dot(f,f), energyR=dot(otherH,otherH);
        precise float supportH=max(energyF-2.*energyR-scaleH.x,0.)/(energyF+energyR+varH);
        addedC=v4_valid?0.:(clamp(g_new,0.,1.)*(1.-gap))*supportH;
        offsetH+=addedC*((f-otherH)-offsetH);
"""+point)
    amount='gap+addedC' if fresh else 'gap'
    apply="""
    precise float amountC="""+amount+""";
    if(amountC>0.){
        precise vec3 requested=clamp((qH-base)+tone,loL,hiL);
        precise vec3 shiftL=requested-d;
        precise float lightG=((shiftL.r+shiftL.g)+shiftL.b)/3.;
        d=amountC>=1.?requested:((d+vec3(lightG))+amountC*(shiftL-vec3(lightG)));
    }
    }
"""
    content=prior['box']+tone(key,False)+motion+restore+tone(key,True)+apply
    old='if (fits >= 1.0) return old_share;'
    assert source.count(old)==1
    code=(source[:start]+content+source[end:]).replace(old,'if (fits >= 1.0) { v4_change=0.; return old_share; }')
    grove['validate'](code)
    for op in ('imageLoad(','imageStore(','texelFetch(','barrier(','post(','st_meta('):
        assert code.count(op)==source.count(op)
    return code

for name,(key,fresh)in plan['PLAN'].items():
    for suffix in ('clean','fault'):
        src=(target/('flint_'+suffix+'.comp')).read_text()
        (target/(name+'_'+suffix+'.comp')).write_text(candidate(src,key,fresh))
