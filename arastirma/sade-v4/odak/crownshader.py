"""Emit four 3.00-only colour curves. The fresh innovation uses existing shader state."""
import runpy
from pathlib import Path
from types import FunctionType
D=Path(__file__).resolve().parent
grove=runpy.run_path(str(D/'groveshader.py'))
plan=runpy.run_path(str(D/'crownplan.py'))
prior=grove['prior']
target=grove['target']

def tone(key,second):
    w=plan['W'][key]
    fn=grove['tone']
    body=FunctionType(fn.__code__,dict(fn.__globals__,plan={'W':{16:[*w[:16],0.]}}))(16,second)
    s=body[:body.index('    precise vec3 tone=')]
    s+="""
    precise float rC=v4_abs(s)*255.;
    precise float leftC=0.,sumC=0.;
"""
    for a,k in zip(w[16:],('min(3.,rC)','min(9.,rC)','min(24.,rC)','min(56.,rC)','rC'),strict=True):
        s+=f'    sumC+={a}*({k}-leftC); leftC={k};\n'
    return s+'    precise vec3 tone=vec3(greyG)+(sumC/max(rC,1.e-8))*(s-vec3(levelG));\n'

def candidate(source,key,fresh):
    start=source.index(prior['box'],source.index('vec3 v4_picture('))
    end=source.index('    if(in_group() && v4_valid && gap<1.)',start)
    restore=prior['restore']
    motion=prior['motion']
    if fresh:
        cond='if(gap>0. || g_new>0.){'
        first='    if(gap>0.){'
        assert motion.count(first)==restore.count(first)==1
        motion=motion.replace(first,'    precise float addedC=0.;\n    '+cond)
        restore=restore.replace(first,'    '+cond)
        point='        if(pc.slot==0u){'
        assert restore.count(point)==1
        restore=restore.replace(point,"""
        addedC=(clamp(g_new,0.,1.)*(1.-gap))*(sqH/(sqH+varH));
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
