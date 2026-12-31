"""Generate a one-pass OpenGL filter and a separate C++ pixel evaluator."""
from pathlib import Path
from . import joint
import package32
from package32 import unique
from win.model_id import parse
ROOT=Path(package32.ROOT)
N=ROOT/'s32/next'
LAYER_NAMES=('f','direct','film','raw','gate','delta','preclip','y')
CHANNELS=(27,3,3,1,1,3,3,3)

def pin(data,spec):
    values=',\n'.join(','.join(map(str,data[i:i+32])) for i in range(0,len(data),32))
    return '''#pragma once
#include <fstream>
#include <cstring>
#include <stdexcept>
#include <vector>
inline constexpr const char* lnr_label="%s";
inline constexpr const char* lnr_sha="%s";
inline constexpr unsigned char lnr_expected[]={%s};
inline void require_model(const char* file){
    std::ifstream in(file,std::ios::binary);
    if(!in)throw std::runtime_error("missing model");
    std::vector<unsigned char> bytes(sizeof(lnr_expected));
    if(!in.read((char*)bytes.data(),bytes.size()) || in.peek()!=EOF)
        throw std::runtime_error("model length");
    if(std::memcmp(bytes.data(),lnr_expected,bytes.size()))
        throw std::runtime_error("wrong model bytes");
}
'''%(spec['name'],spec['sha256'],values)

def header(spec):
    h=(ROOT/'runtime/model.h').read_text().replace('h[5]','h[12]').replace('*)h,20','*)h,48')
    return h[:h.index('bool spatial=')]+'''if(h[0]!=0x33474e4c || version!=%d || w!=%d || h[3]!=%d ||
          h[5]!=1 || h[6]!=709 || h[7]!=1 || h[8]!=0 || h[9]!=32 || h[10]!=3 || h[11]!=3)
            throw std::runtime_error("LNG3 pixel layout");
        '''%(spec['version'],spec['width'],spec['params'])+h[h.index('p.resize('):]

def bridge(version):
    s=package32.bridge()
    s=unique(s,'m.version!=2',f'm.version!={version}')
    s=unique(s,'draw<int(m.w/4)||attach<int(m.w/4)||samples<int(m.w/4+1)','draw<1||attach<1||samples<1')
    s=s.replace('m.p.size()*4+20','m.p.size()*4+48').replace('lnr_expected+20','lnr_expected+48')
    s=unique(s,'capture=capture||target;', '''capture=capture||target||(diagnose&&(playCount==1||playCount==2||playCount>=option("G2_MIN",0)&&activity>=duration));''')
    return s

def cpu(m):
    from contextnet import FAR,NEAR
    import adapt,projection
    c=(N/'transport.cpp').read_text().replace('DIRECTIONS',','.join('{%d,%d}'%v for v in FAR+NEAR))
    mark='            const float* p=m.p.data();'
    c=unique(c,mark,(N/'pool.cpp').read_text()+mark)
    c=projection.cpp(adapt.cpp(c))
    c=c[:c.index('        const float* params=')]+c[c.index('        for(int j=0;j<h;j++)for(int i=0;i<w;i++){'):]
    c=unique(c,'#include <array>','#include <array>\n#include <string>\n#include <random>')
    c=c[:c.index('    int n=w*h')]+'''    int n=w*h;
    std::string mode=argc==5?argv[4]:"normal";
    const bool layers=mode=="layers";
    if(!(layers||mode=="normal"||mode=="zero"||mode=="one"||mode=="mean"||mode=="shuffle"||mode=="off"))
        throw std::runtime_error("intervention mode");
    std::vector<V> src(n),out(n),direct(n),film(n),delta(layers?n:0),pre(layers?n:0);
    std::vector<float> gate(n),raw(layers?n:0),features(layers?27*n:0);
'''+c[c.index('    auto write='):]
    c=unique(c,'float* a=&first[idx*c+j*24],*b=&second[idx*c+j*24];','float a[24],b[24];')
    calc='''            float act[12],z;
            layer(f,act,24,12,true);
            layer(act,&z,12,1,false);
            float r=.5f+z;
'''
    c=c[:c.index('            for(int k=0;k<3;k++)delta[idx]')]+calc+'''            gate[idx]=sat(r);
            direct[idx]=hats[0];film[idx]=hats[1];
            if(layers){
                float* dst=features.data()+27*idx;
                std::copy(f,f+24,dst);
                dst[24]=g;dst[25]=dip;dst[26]=dark;
                raw[idx]=r;
            }
        }
        if(mode=="zero"||mode=="one")std::fill(gate.begin(),gate.end(),mode=="one"?1.f:0.f);
        if(mode=="mean"){
            double sum=0;for(auto v:gate)sum+=v;
            std::fill(gate.begin(),gate.end(),float(sum/n));
        }
        if(mode=="shuffle"){
            std::mt19937 rng(391);
            for(int i=0;i<n-1;++i)std::swap(gate[i],gate[i+rng()%(n-i)]);
        }
        for(int i=0;i<n;i++)for(int k=0;k<3;k++){
            float d=film[i][k]+(direct[i][k]-film[i][k])*gate[i];
            float v=src[i][k]+(mode=="off"?0.f:d);
            if(!std::isfinite(v))throw std::runtime_error("nonfinite output");
            if(layers){delta[i][k]=d;pre[i][k]=v;}
            out[i][k]=clamp(v,0.f,1.f);
        }
        if(layers){write(features);write(direct);write(film);write(raw);write(gate);write(delta);write(pre);}
'''+c[c.index('        write(out);'):]
    if m.version==15:return c
    c=unique(c,'mode=="off"))','mode=="off"||mode=="center"||mode=="near"||mode=="far"||mode=="nosupport"||mode=="noshadow"||mode=="nores"||mode=="nofree"))')
    c=unique(c,mark,'''            if(mode=="center"){std::fill(f+6,f+24,0.f);g=1.f;dip=dark=0.f;}
            if(mode=="near")std::fill(f+12,f+24,0.f);
            if(mode=="far")std::fill(f+6,f+12,0.f);
            if(mode=="nosupport")g=1.f;
            if(mode=="noshadow")dip=dark=0.f;
'''+mark)
    return joint.cpu(c,m)

def dense(module,src,n=3):
    from deploy import number
    terms=[]
    for w,b in zip(module.weight.detach().numpy(),module.bias.detach().numpy()):
        row=[number(b)]
        for i in range(0,len(w),n):
            word=','.join(map(number,w[i:i+n]))
            row.append(f'dot({src}[{i//n}],vec{n}({word}))')
        terms.append('+'.join(row))
    return terms

def fragment(m):
    if m.version>=17:return joint.fragment(m,dense)
    import projection,adapt
    gl=projection.glsl(adapt.response(m,False))
    gl=unique(gl,'uniform sampler2D A[1];','')
    gl=gl[:gl.index('return d1+(d0-d1)*texelFetch')]
    a=dense(m.selector[0],'f')
    gl+='vec4 act[3];\n'
    for i in range(3):
        gl+=f'act[{i}]=max(vec4(0),vec4('+','.join(a[4*i:4*i+4])+'));\n'
    gl+='float rawGate=.5+('+dense(m.selector[2],'act',4)[0]+');\n'
    return gl+'''float gate=clamp(rawGate,0.,1.);
vec3 delta=d1+(d0-d1)*gate;
#ifdef PIXEL_TRACE
for(int i=0;i<24;i++)values[i]=f[i/3][i%3];
values[24]=g;values[25]=dip;values[26]=dark;
for(int i=0;i<3;i++){
    values[27+i]=d0[i];values[30+i]=d1[i];values[35+i]=delta[i];
    values[38+i]=x[i]+delta[i];values[41+i]=clamp(x[i]+delta[i],0.,1.);
}
values[33]=rawGate;values[34]=gate;
#endif
return delta;
}
'''

def shader(m):
    source='''#version 330 compatibility
uniform sampler2D X;
layout(location=0)out vec4 Y;
#ifdef PIXEL_TRACE
uniform int groupIndex;
float values[44];
vec3 lin(vec3 x){return x;}
#else
vec3 lin(vec3 u){return mix(u/12.92,pow((u+.055)/1.055,vec3(2.4)),greaterThan(u,vec3(.04045)));}
#endif
vec3 enc(vec3 u){return mix(12.92*u,1.055*pow(u,vec3(1./2.4))-.055,greaterThan(u,vec3(.0031308)));}
vec3 tap(ivec2 p){return lin(texelFetch(X,clamp(p,ivec2(0),textureSize(X,0)-1),0).rgb);}
'''+fragment(m)+'''
void main(){
    ivec2 q=ivec2(gl_FragCoord.xy);
    vec4 raw=texelFetch(X,q,0);
    vec3 x=lin(raw.rgb);
    vec3 d=response(q,x);
#ifdef PIXEL_TRACE
    int i=4*groupIndex;
    Y=vec4(values[i],values[i+1],values[i+2],values[i+3]);
#else
    Y=vec4(enc(clamp(x+d,0.,1.)),raw.a);
#endif
}
'''

    return source if m.version==15 else source.replace('float values[44]','float values[52]')

def layout(version):
    return (LAYER_NAMES,CHANNELS) if version==15 else (LAYER_NAMES+('free',),(27,3,3,3,3,3,3,3,3))

def sources(path,label):
    import pnet
    path=Path(path)
    data=path.read_bytes()
    model=pnet.load(path)
    spec=parse(data,label)
    if pnet.encode(model)!=data or spec['version'] not in (15,17,18,19,20,21) or (spec['version']==15 and spec['params']!=2867):
        raise ValueError('unexpected pixel model')
    gl=(ROOT/'game/filter.h').read_text()
    gl=gl[:gl.index('inline std::string gen(')]+'''inline std::string fast_shader(const Model&){return R"LNR('''+shader(model)+''')LNR";}
'''+gl[gl.index('struct Guard'):]
    gl=unique(gl,'g=m.version==3?0:m.w/4','g=0')
    gl=unique(gl,'g?gen(m,i):fast_shader(m)','fast_shader(m)')
    return {'game/bridge.cpp':bridge(model.version),'game/filter.h':gl,'game/pin.h':pin(data,spec),
            'runtime/model.h':header(spec),'runtime/cpu.cpp':cpu(model),
            **{k:(ROOT/k).read_text()for k in ['game/target.h','game/blocks.h']}}
