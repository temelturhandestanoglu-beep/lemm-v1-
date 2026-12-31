"""P20, the same P17 evaluated at two footprints, with a scalar luminance update."""
from pathlib import Path
import json,math,struct,sys
from engine import native_pixel,runner,diagnose
from stride.p17d3 import MODEL,SHA,isolate

LABEL='p20'
HERE=Path(__file__).resolve().parent
GATE=HERE/'gate.json'
WORK=runner.ROOT/'.work/pixel/wide/.tmp'
once=runner.unique

def weights(path=GATE):
    a=json.loads(Path(path).read_bytes())['weights']
    if not isinstance(a,list) or len(a)!=5 or not all(type(v) in (float,int) and math.isfinite(v) for v in a):
        raise ValueError('five finite coefficients required')
    return list(struct.unpack('<5f',struct.pack('<5f',*a)))

def cpu(src,a):
    before=src[:src.index('    if(!(layers||')]
    rgb=src[src.index('    auto rgb='):src.index('    const bool split=')]
    frames=src[src.index('    const int width='):src.index('            auto tap=')]
    branch=src[src.index('            auto tap='):src.index('            if(mode=="center")')]
    branch+=src[src.index('            const float* p='):src.index('            for(int j=0;j<3;j++){\n                float bias=')]
    branch=once(branch,'return src[clamp(y+j,0,h-1)*w+clamp(x+i,0,w-1)];',
                 'return src[clamp(y*pitch+j,0,h-1)*w+clamp(x*pitch+i,0,w-1)];')
    literal=','.join('%.9ef'%v for v in a)
    return before+'''    if(!(layers||mode=="normal"||mode=="zero"||mode=="one"||mode=="off"))
        throw std::runtime_error("unsupported P20 mode");
    std::vector<V> src(n),out(n);
    std::vector<std::array<float,24>> trace(layers?n:0);
    constexpr float slope[5]={'''+literal+'''};
'''+rgb+frames+'''            auto branch=[&](int pitch,float* dest)->V{
'''+branch+'''            std::copy(f,f+24,dest);dest[24]=g;dest[25]=dip;dest[26]=dark;
            V d;
            float gate=sat(.5f+heads[6]);
            for(int j=0;j<3;j++){
                float bias=j?0.f:shadow;
                float film=heads[j]*g+bias;
                float direct=heads[j+3]*g+bias;
                d[j]=film+(direct-film)*gate+clamp(heads[j+9],-.1f,.1f)*g;
            }
            return rgb(d);
            };
            float F[27],G[27];
            V fine=branch(1,F),wide=branch(3,G),change;
            float close=(F[6]+F[7]+F[8])/3.f;
            float dist=(abs(F[12]-G[12])+abs(F[13]-G[13])+abs(F[14]-G[14]))/3.f;
            float raw=slope[0]+slope[1]*close+slope[2]*dist+slope[3]*F[24]+slope[4]*G[24];
            float u=mode=="zero"?0.f:mode=="one"?1.f:clamp(raw,0.f,1.f);
            for(int k=0;k<3;k++)change[k]=wide[k]-fine[k];
            float diff=lum(change),add=u*diff;
            for(int k=0;k<3;k++){
                float d=mode=="off"?0.f:fine[k]+add;
                float pre=src[idx][k]+d;
                if(!std::isfinite(pre))throw std::runtime_error("nonfinite output");
                out[idx][k]=clamp(pre,0.f,1.f);
                if(layers){
                    auto& t=trace[idx];
                    t[k]=fine[k]; t[3+k]=wide[k];t[14+k]=d;t[17+k]=pre;t[20+k]=out[idx][k];
                }
            }
            if(layers){
                auto& t=trace[idx];
                t[6]=close;t[7]=dist;t[8]=F[24];t[9]=G[24];
                t[10]=raw;t[11]=u;t[12]=diff;t[13]=add;t[23]=0.f;
            }
        }
        if(layers)write(trace);else write(out);
'''+src[src.index('        ++frames;'):]

def shader(gl,a):
    if gl.count('tap(q+ivec2(')!=49 or gl.count('tap(')!=50:raise ValueError('P17 sampler changed')
    gl=gl.replace('tap(q+ivec2(','tap(q+pitch*ivec2(')
    gl=once(gl,'vec3 response(ivec2 q,vec3 x){','vec3 branch(ivec2 q,vec3 x,int pitch,out vec3 nearRGB,out vec3 color,out float mask){')
    start=gl.index('#ifdef PIXEL_TRACE',gl.index('vec3 delta=rgb('))
    stop=gl.index('void main(){',start)
    gl=gl[:start]+'''nearRGB=f[2];color=f[4];mask=g;
return delta;
}
float mean3(vec3 v){return (v.r+v.g+v.b)/3.;}
vec3 response(ivec2 q,vec3 x){
    vec3 a,b,c,d;
    float normalMask,wideMask;
    vec3 fine=branch(q,x,1,a,b,normalMask);
    vec3 wide=branch(q,x,3,c,d,wideMask);
    float closeVal=mean3(a),dist=mean3(abs(b-d));
    float rawValue=('''+')+('.join('%.9e'%v+term for v,term in zip(a,['','*closeVal','*dist','*normalMask','*wideMask']))+''');
    float u=clamp(rawValue,0.,1.);
    float diff=L(wide-fine),add=u*diff;
    vec3 delta=fine+vec3(add);
#ifdef PIXEL_TRACE
    for(int k=0;k<52;k++)values[k]=0.;
    for(int k=0;k<3;k++){
        values[k]=fine[k];values[3+k]=wide[k];values[14+k]=delta[k];
        values[17+k]=x[k]+delta[k];values[20+k]=clamp(x[k]+delta[k],0.,1.);
    }
    values[6]=closeVal;values[7]=dist;values[8]=normalMask;values[9]=wideMask;
    values[10]=rawValue;values[11]=u;values[12]=diff;values[13]=add;
#endif
    return delta;
}
'''+gl[stop:]
    return gl

def adapt(src,a):
    out=src.copy()
    out['game/filter.h']=shader(src['game/filter.h'],a)
    out['runtime/cpu.cpp']=cpu(src['runtime/cpu.cpp'],a)
    return out

def generate(model,label,a,local):
    if label!=LABEL or runner.sha(Path(model))!=SHA:raise ValueError('P20 identity')
    method=runner.local_sources if local else native_pixel.sources
    return adapt(method(model,label),a)

def sources(model=MODEL,label=LABEL):return generate(model,label,weights(),False)
def local_sources(model=MODEL,label=LABEL):return generate(model,label,weights(),True)

def components():
    e=isolate(runner)
    e.WORK=WORK
    a=weights()
    e.SETTINGS=dict(runner.SETTINGS,sampling_steps=[1,3],extent_pixels=90,gate=a,
        gate_sha=runner.digest(struct.pack('<5f',*a)),generator=runner.sha(Path(__file__)),
        mix='P17 plus local scalar times Rec.709 luminance difference, then clamp RGB')
    e.local_sources=lambda m,s:generate(m,s,a,True)
    d=isolate(diagnose)
    d.e=e
    return e,d

def run(out):
    if out.exists():raise FileExistsError(out)
    engine,d=components()
    home=engine.install(MODEL,LABEL)
    print(engine.verify(home)['package'],flush=True)
    result=d.run(home)
    if result['spec']['name']!=LABEL or result['spec']['sha256']!=SHA or weights()!=engine.SETTINGS['gate']:
        raise ValueError('candidate identity changed')
    with out.open('xb')as f:f.write(engine.encode(result))
    print('passed',result['passed'],'ticks',result['summary']['tick'],
          'active',max(r['credited_s']for r in result['active']),flush=True)
    for row in result['samples']:
        print(row['ordinal'],row['max_rgb8']['all'],row['visible_center'],row['passed'])
    return result['passed']

if __name__=='__main__':
    raise SystemExit(0 if run(Path(sys.argv[1])) else 2)
