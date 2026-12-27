"""Four shared-brightness predictors. All temporal reads and writes are inherited unchanged."""
import runpy
from pathlib import Path
D=Path(__file__).resolve().parent
prior=runpy.run_path(str(D/'lockshader.py'))
plan=runpy.run_path(str(D/'groveplan.py'))
target,validate=prior['target'],prior['validate']

def avg(z):
    return f'((({z}.r+{z}.g)+{z}.b)/3.)'

def tone(n,repair):
    a,b=('pH-x','qH-pH') if repair else ('a','b')
    code=f"""
    precise vec3 ag={a}, bg={b};
    precise float levelG={avg('s')};
    precise vec3 dxG=x-vec3({avg('x')});
    precise float spreadG=dot(dxG,dxG), chromaG=spreadG/(spreadG+{(18./255.)**2});
    precise float ssG=dot(s,s),ttG=dot(t,t), supportG=ssG*(1./(ssG+ttG+{12./255.**2}));
    precise vec3 tcG=chromaG*t, trG=(s*supportG)*supportG;
    precise float greyG=0.;
"""
    if n==16:
        code+="""
    precise vec3 usG=4.*s,ubG=4.*bg;
    precise vec3 srG=s/sqrt(1.+usG*usG),brG=bg/sqrt(1.+ubG*ubG);
    precise vec3 csG=clamp(64.*s,-1.,1.);
"""
    def curve(z):
        return f'(({z}*abs({z}))/((.03125+x.b)+abs({z})))'
    expr=['levelG',avg('t'),'bg.g',curve('bg.b'),avg('tcG'),avg('trG'),
          '(bg.r/(1.+16.*abs(bg.r)))','(bg.g/(1.+8.*x.g))',avg('srG'),'('+avg('csG')+'/64.)',
          'min(abs(bg.r),min(abs(bg.g),abs(bg.b)))','max(min(s.r,s.g),min(max(s.r,s.g),s.b))',
          curve('t.b'),'(s.b/(1.+16.*abs(s.b)))','(ag.b/(1.+8.*x.b))',avg('brG')]
    w=plan['W'][n]
    for k,v in zip(w[:-1],expr[:n],strict=True):
        code+='    greyG+='+str(k)+'*'+v+';\n'
    return code+'    precise vec3 tone=vec3(greyG)+'+str(w[-1])+'*(s-vec3(levelG));\n'

apply="""
    precise vec3 requested=clamp((qH-base)+tone,loL,hiL);
    precise vec3 shiftL=requested-d;
    precise float lightG=((shiftL.r+shiftL.g)+shiftL.b)/3.;
    d+=vec3(lightG);
"""
transport="""
    d=gap>=1.?requested:d+gap*(shiftL-vec3(lightG));
"""
for name,(width,carry) in plan['PLAN'].items():
    for suffix in ('clean','fault'):
        source=(target/('flint_'+suffix+'.comp')).read_text()
        start=source.index(prior['box'],source.index('vec3 v4_picture('))
        end=source.index('    if(in_group() && v4_valid && gap<1.)',start)
        code=(source[:start]+prior['box']+tone(width,False)+prior['motion']+prior['restore']+
              tone(width,True)+apply+(transport if carry else '')+'    }\n'+source[end:])
        validate(code)
        for word in ('imageLoad(','imageStore(','texelFetch(','barrier(','post(','st_meta('):
            assert code.count(word)==source.count(word)
        (target/(name+'_'+suffix+'.comp')).write_text(code)
