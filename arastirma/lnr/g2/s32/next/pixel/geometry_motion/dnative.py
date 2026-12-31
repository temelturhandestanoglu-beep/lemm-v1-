"""Generate a single model-pinned C++ reference and resident GLSL pass."""
from pathlib import Path
from engine import native_pixel as base
from package32 import unique
import gmformat, gmnet

GL=r"""
uniform sampler2D GeoNow,GeoPrev;
vec4 surfaceAt(ivec2 p){
    ivec2 s=textureSize(GeoNow,0);
    p=clamp(p,ivec2(0),s-1);
    vec4 a=texelFetch(GeoNow,p,0);
    vec2 u=vec2(p)+a.yz*vec2(1.,-1.);
    if(!(a.w>0.&&all(greaterThanEqual(u,vec2(0)))&&all(lessThanEqual(u,vec2(s-1)))))a.yzw=vec3(0);
    return a;
}
const ivec2 offsets[4]=ivec2[4](ivec2(1,0),ivec2(-1,0),ivec2(0,-1),ivec2(0,1));
"""
STEP=r"""
vec4 p0=surfaceAt(q);
float scaleV=min(.25,45./float(textureSize(X,0).y)),flow=0.;
float zz[4];float farY=0.;
for(int k=0;k<4;k++){
    ivec2 off=offsets[k];vec4 p1=surfaceAt(q+off);
    zz[k]=(p0.x>0.&&p1.x>0.)?clamp((p1.x-p0.x)*10./max(p0.x,1e-6),-1.,1.):0.;
    if(p0.w>0.&&p1.w>0.)flow=max(flow,max(abs(p0.y-p1.y),abs(p0.z-p1.z)));
    if(RADIUS>0){
        float amount=1.;
        for(int t=1;t<=3;t++){
            float z1=surfaceAt(q+off*max(1,t*RADIUS/3)).x;
            if(!(z1>0.&&p0.x>0.&&abs(z1-p0.x)<.04*p0.x))amount=.125;
        }
        farY+=amount*(L(tap(q+off*RADIUS))-l)*.25;
    }
}
float same=0.,occ=0.;
if(HISTORY&&p0.w>0.&&p0.x>0.){
    vec2 uv=vec2(q)+p0.yz*vec2(1.,-1.);
    ivec2 ij=ivec2(floor(uv));
    vec2 frac=uv-vec2(ij);
    for(int i=0;i<4;i++){
        ivec2 o=ivec2(i%2,i/2);
        vec2 ww=1.-abs(frac-vec2(o));
        float z1=texelFetch(GeoPrev,min(ij+o,textureSize(X,0)-1),0).x;
        float tol=1e-5+.0075*p0.w;
        if(z1>0.&&abs(z1-p0.w)<=tol)same+=ww.x*ww.y;
        if(z1>0.&&z1<p0.w-tol)occ+=ww.x*ww.y;
    }
}
vec3 geom[8]=vec3[8](delta*4.,x,f[1],f[2],vec3(zz[0],zz[1],zz[2]),
    vec3(zz[3],clamp(p0.yz*scaleV,-1.,1.)),vec3(min(1.,flow*2.*scaleV),float(p0.x>0.),float(p0.w>0.)),
    vec3(same,occ,farY));
"""

def glsl(m):
    code=base.shader(m.rgb)
    code=unique(code,'uniform sampler2D X;','uniform sampler2D X;\n'+GL)
    idx=code.index('vec4 h1[')
    if m.flags&128:
        code=code[:idx]+'float rank0=g;\n'+code[idx:]
        idx=code.index('vec4 h1[')
    if m.flags&8:
        code=code[:idx]+'''for(int k=4;k<8;k++)f[k]=vec3(0);
g=clamp(80.*spread(x),0.,1.);dip=0.;dark=0.;
'''+code[idx:]
    rad='int(float(textureSize(X,0).y)/12.+.5)' if m.radius==180 else str(m.radius)
    extension=STEP.replace('RADIUS',rad).replace('HISTORY',str(bool(m.flags&4)).lower())
    if not m.flags&1:extension+='geom[4]=vec3(0);geom[5].x=0.;geom[6].y=0.;geom[7].xy=vec2(0);\n'
    if not m.flags&2:extension+='geom[5].yz=vec2(0);geom[6].xz=vec2(0);geom[7].xy=vec2(0);\n'
    terms=base.dense(m.branch[0],'geom')
    extension+=f'vec4 hidden[{m.hidden//4}];\n'
    for i in range(0,m.hidden,4):
        extension+=f'hidden[{i//4}]=max(vec4(0),vec4('+','.join(terms[i:i+4])+'));\n'
    extension+='vec4 adjust=vec4('+','.join(base.dense(m.branch[2],'hidden',4))+');\n'
    extension+='vec3 corr=adjust.xyz*.1;\n'
    if m.flags&64:extension+='corr=rgb(corr);\n'
    extension+='delta=delta*(1.+clamp(adjust.w,-1.,1.))+corr*g;\n'
    if m.flags&16:extension+='delta*=clamp(40.*spread(x)-.2,0.,1.);\n'
    if m.flags&32:extension+='delta*=.1+.9*geom[6].y;\n'
    if m.flags&128:extension+='delta=clamp(delta*clamp((rank0-.2)*1.25,0.,1.),-.96*x,.96*(1.-x));\n'
    mark='vec3 delta=rgb(film+gate*(direct-film)+addition);'
    return unique(code,mark,mark+'\n'+extension)

CPU=r"""
            int xx=i%w,yy=i/w;
            auto surface=[&](int a,int b){
                a=clamp(a,0,w-1);b=clamp(b,0,h-1);
                auto q=GeoNow[b*w+a];
                if(!(q[3]>0&&a+q[1]>=0&&a+q[1]<=w-1&&b+q[2]>=0&&b+q[2]<=h-1))q[1]=q[2]=q[3]=0;
                return q;
            };
            auto center=surface(xx,yy);
            float sc=min(.25f,45.f/h),df=0;
            float geom[24]={};
            for(int t=0;t<3;t++)geom[t]=d[t]*4;
            std::copy(local[i].begin(),local[i].end(),geom+3);
            const int radius=RADIUS;
            for(int k=0;k<4;k++){
                int dx=dirs[k+16][0],dy=dirs[k+16][1];
                auto q=surface(xx+dx,yy+dy);
                if(q[0]>0&&center[0]>0)
                    geom[12+k]=clamp(10*(q[0]-center[0])/max(center[0],1e-6f),-1.f,1.f);
                if(q[3]>0&&center[3]>0)
                    df=max(df,max(abs(center[1]-q[1]),abs(center[2]-q[2])));
                if(radius>0){
                    float amount=1;
                    for(int t=1;t<=3;t++){
                        int stride=max(1,t*radius/3);
                        float z=surface(xx+dx*stride,yy+dy*stride)[0];
                        if(!(z>0&&center[0]>0&&abs(z-center[0])<.04f*center[0]))amount=.125f;
                    }
                    auto u=src[clamp(yy+dy*radius,0,h-1)*w+clamp(xx+dx*radius,0,w-1)];
                    geom[23]+=amount*(lum(u)-lum(src[i]))*.25f;
                }
            }
            geom[16]=clamp(center[1]*sc,-1.f,1.f);
            geom[17]=clamp(center[2]*sc,-1.f,1.f);
            geom[18]=min(1.f,2*sc*df);
            geom[19]=center[0]>0;
            geom[20]=center[3]>0;
            if(HISTORY&&center[3]>0&&center[0]>0){
                float qx=xx+center[1],qy=yy+center[2],tol=1e-5f+.0075f*center[3];
                for(int t=0;t<4;t++){
                    int a=int(qx)+t%2,b=int(qy)+t/2;
                    float wt=(1-abs(qx-a))*(1-abs(qy-b));
                    float z=GeoPrev[min(b,h-1)*w+min(a,w-1)][0];
                    if(z>0&&abs(z-center[3])<=tol)geom[21]+=wt;
                    if(z>0&&z<center[3]-tol)geom[22]+=wt;
                }
            }
            ABLATE
            float hidden[HIDDEN],adjust[4];
            const float* co=m.p.data()+1502;
            auto dense=[&](const float* in,int a,float* out,int b,bool relu){
                for(int z=0;z<b;z++){
                    float v=co[a*b+z];
                    for(int t=0;t<a;t++)v+=in[t]*co[a*z+t];
                    out[z]=relu?max(v,0.f):v;
                }
                co+=a*b+b;
            };
            dense(geom,24,hidden,HIDDEN,true);
            dense(hidden,HIDDEN,adjust,4,false);
            V corr{adjust[0]*.1f,adjust[1]*.1f,adjust[2]*.1f};
            OPPONENT
            for(int t=0;t<3;t++)d[t]=(d[t]*(1+clamp(adjust[3],-1.f,1.f))+corr[t]*support[i])*GUARD;
"""

def cpu(m):
    c=base.cpu(m.rgb)
    mark='throw std::runtime_error("short");'
    c=unique(c,mark,mark+'''
        std::vector<std::array<float,4>> GeoNow(n),GeoPrev(n);
        for(auto* a:{&GeoNow,&GeoPrev})if(!std::cin.read((char*)a->data(),16*n))throw std::runtime_error("short geometry");
        std::vector<std::array<float,9>> local(n);
        std::vector<float> support(n),ranks(n);
''')
    mark='const float* p=m.p.data();'
    c=unique(c,mark,'ranks[idx]=g;'+('std::fill(f+12,f+24,0.f);g=sat(80*spread(x));dip=dark=0.f;' if m.flags&8 else '')+
             'std::copy(f,f+9,local[idx].begin());support[idx]=g;'+mark)
    ext=CPU.replace('HIDDEN',str(m.hidden)).replace('RADIUS','int(h/12.f+.5f)' if m.radius==180 else str(m.radius))
    ext=ext.replace('HISTORY',str(bool(m.flags&4)).lower()).replace('OPPONENT','corr=rgb(corr);' if m.flags&64 else '')
    guard=('clamp(40*spread(src[i])-.2f,0.f,1.f)' if m.flags&16 else '1.f')+('*(.1f+.9f*geom[19])' if m.flags&32 else '')
    off=('std::fill(geom+12,geom+16,0.f);geom[19]=geom[21]=geom[22]=0;' if not m.flags&1 else '')
    if not m.flags&2:off+='geom[16]=geom[17]=geom[18]=geom[20]=geom[21]=geom[22]=0;'
    if m.flags&128:ext+='for(int t=0;t<3;t++)d[t]=clamp(d[t]*clamp((ranks[i]-.2f)*1.25f,0.f,1.f),-.96f*src[i][t],.96f*(1.f-src[i][t]));'
    if not m.flags&128:c=c.replace(',ranks(n);',';').replace('ranks[idx]=g;','')
    return unique(c,'d=rgb(d);' ,'d=rgb(d);'+ext.replace('GUARD',guard).replace('ABLATE',off))

def sources(path,label):
    data=Path(path).read_bytes()
    spec=gmformat.parse(data,label)
    m=gmnet.decode(data)
    if gmnet.encode(m)!=data:raise ValueError('LGM1 round trip')
    h=base.header(spec).replace('0x33474e4c','0x314d474c').replace('LNG3','LGM1')
    h=unique(h,'h[7]!=1 || h[8]!=0 || h[9]!=32 || h[10]!=3 || h[11]!=3',
             f'h[7]!=24 || h[8]!={m.flags} || h[9]!=32 || h[10]!={m.radius} || h[11]!={m.hidden}')
    src=base.sources(gmnet.PARENT,'p07m')
    src['game/filter.h']=unique(src['game/filter.h'],base.shader(gmnet.pnet.load(gmnet.PARENT)),glsl(m))
    src.update({'game/bridge.cpp':base.bridge(31),'game/pin.h':base.pin(data,spec),
                'runtime/model.h':h,'runtime/cpu.cpp':cpu(m)})
    return src
