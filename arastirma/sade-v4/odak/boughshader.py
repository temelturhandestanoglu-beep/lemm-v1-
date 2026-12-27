"""Compile a matched four-way 3.00 experiment. No extra fetches, stores, or barriers."""
import runpy
from pathlib import Path
from types import FunctionType
D=Path(__file__).resolve().parent
grove=runpy.run_path(str(D/'groveshader.py'))
plan=runpy.run_path(str(D/'boughplan.py'))
prior=grove['prior']
target=grove['target']
avg=grove['avg']
def tone(key,second):
    w=plan['W'][key]
    if key=='short':
        a,b=('pH-x','qH-pH') if second else ('a','b')
        s=f"""
    precise vec3 ag={a}, bg={b};
    precise vec3 dxG=x-vec3({avg('x')});
    precise float spreadG=dot(dxG,dxG), chromaG=spreadG/(spreadG+{(18./255.)**2});
    precise float greyG=0.;
"""
        def curve(z,c):return f'(({z}*abs({z}))/((.03125+x.{c})+abs({z})))'
        expr=('s.g',curve('t.g','g'),'bg.g*chromaG','clamp(ag.g,-4./255.,4./255.)','t.b/(1.+8.*x.b)',
          curve('s.g','g'),'abs(ag.g)','clamp(s.b,-4./255.,4./255.)','ag.r*abs(dxG.r)','s.r*x.r',
          'bg.r*((x.r-.3)*(x.r-.3))',curve('ag.r','r'))
        for z,v in zip(w[:-6],expr,strict=True):s+=f'    greyG+={z}*({v});\n'
    else:
        fn=grove['tone']
        body=FunctionType(fn.__code__,dict(fn.__globals__,plan={'W':{16:[*w[:16],0.]}}))(16,second)
        s=body[:body.index('    precise vec3 tone=')]
        s+=f"""
    precise float gateB=ttG/(ttG+{(30./255.)**2});
    precise vec3 remB=bg-brG;
"""
        expr=('remB.r','remB.g','remB.b','ag.b/(1.+8.*x.b)','(t.b*abs(t.b))/((.03125+x.b)+abs(t.b))',f'{avg("t")}*chromaG')
        for z,v in zip(w[16:22],expr,strict=True):s+=f'    greyG+={z}*(gateB*({v}));\n'
    s+='    precise vec3 hueB=vec3(0.), prevB=vec3(0.), currB;\n'
    for z,t in zip(w[-6:-1],(-24.,-6.,0.,6.,24.),strict=True):
        s+=f'    currB=min(ag,vec3({t}/255.))-vec3({min(0.,t)}/255.);\n'
        if z:s+=f'    hueB+={z}*(currB-prevB);\n'
        s+='    prevB=currB;\n'
    if w[-1]:s+=f'    hueB+={w[-1]}*(ag-prevB);\n'
    s+=f'    precise vec3 tone=vec3(greyG)+(hueB-vec3({avg("hueB")}));\n'
    return s

WALL="""            if(pc.strength_delta==1. && in_group() && v4_valid && v4_gap==0. && g_new>0. &&
               length(g_moves*pc.mscale)<.25 && v4_change==0.) {
                precise vec3 orgP=clamp(g_first,0.,1.),orgQ=clamp(g_both,0.,1.);
                precise float halfD=127.5*max(v4_abs(orgP-first),v4_abs(orgQ-o));
                precise float pairW=(.5*g_new)/sqrt(g_new*g_new+halfD*halfD);
                first=mix(first,orgP,pairW);
                o=mix(o,orgQ,pairW);
            }
"""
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
        precise float opposedB=max(-dot(f,errorH),0.);
        precise float supportH=opposedB/((dot(f,f)+sqH)+varH);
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
    marker='            // V4_ROUTE'
    assert code.count(marker)==1
    code=code.replace(marker,WALL+marker)
    grove['validate'](code)
    for op in ('imageLoad(','imageStore(','texelFetch(','barrier(','post(','st_meta('):
        assert code.count(op)==source.count(op)
    return code

for name,(key,fresh)in plan['PLAN'].items():
    for suffix in ('clean','fault'):
        src=(target/('flint_'+suffix+'.comp')).read_text()
        (target/(name+'_'+suffix+'.comp')).write_text(candidate(src,key,fresh))
