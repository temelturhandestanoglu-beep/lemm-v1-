"""Unroll a single full-resolution fragment pass. No intermediate feature textures."""
from contextnet import NEAR,FAR
from radiance import HERE
from package32 import unique

def number(x):
    return format(float(x),'.9e')
def fragment(m,vk=False):
    if m.version in (13,14):
        import adapt
        source=adapt.response(m,vk)
        if m.version==14:
            import projection
            return projection.glsl(source)
        return source
    pre='''float L(vec3 v){return dot(v,vec3(.2126,.7152,.0722));}
float spread(vec3 v){return max(max(v.r,v.g),v.b)-min(min(v.r,v.g),v.b);}
vec3 response(ivec2 q,vec3 x){
float l=L(x),area=0.,purity=0.;
vec3 a=vec3(0),b=vec3(0),mean=vec3(0),dev=vec3(0),peak=vec3(0);
'''
    def sample(x,y):return 'tap(q+ivec2(%d,%d))'%(x,y if vk else -y)
    for x,y in NEAR:
        pre+='{vec3 v='+sample(x,y)+'-x;a+=min(abs(v),.16);b+=clamp(v,-.075,.075);}\n'
    for i,(x,y) in enumerate(FAR):
        pre+=f'vec3 v{i}={sample(x,y)};mean+=v{i}/16.;purity+=spread(v{i});\n'
    for i in range(16):
        pre+=f'{{vec3 z=abs(cross(v{i}-x,v{(i+5)%16}-x));area=max(area,max(max(z.x,z.y),z.z));dev+=abs(v{i}-mean);}}\n'
    for dx in [-6,6,-12,12,-18,18]:
        pre+='{vec3 z='+sample(dx,-1)+';'
        for dy in (0,1,2):pre+='z=min(z,'+sample(dx,dy)+');'
        pre+='peak=max(peak,z);}\n'
    pre+='''vec3 f[8]=vec3[8](x,(x-l)/(.06+l),a*1.5,b*2.,mean,(mean-L(mean))*3.,dev*.25,peak);
float g=clamp((area-.014)*64.,0.,1.),gray=clamp(1.-80.*spread(x),0.,1.);
float dip=max(0.,min(l,L(v8))-L(v0))*gray,dark=max(0.,l-L(v10))*gray*clamp(1.-L(v10)*6.,0.,1.);
'''
    if m.version==2:pre+='g=1.;\n'
    if m.version>=5:
        pre+='''float level=min(min(L(tap(q+ivec2(2,0))),L(tap(q+ivec2(4,0)))),L(v0));
dip=max(0.,l-level)*gray*clamp((L(v8)-level)*7.-1.,0.,1.)*clamp(1.-40.*purity,0.,1.);
dark*=clamp(1.-40.*purity,0.,1.);
'''
    if m.version>=9:
        pre+="vec3 aa=vec3(0),bb=vec3(0),cc=vec3(0);float ang=0.;\n"
        for i,(x,y) in enumerate([(-24,7),(24,-7),(8,24),(-8,-24),(-23,-17),(23,17),(21,-21),(-21,21)],16):
            pre+=f'vec3 v{i}={sample(x,y)};\n'
        for i in range(24):
            pre+=f"""{{vec3 q=v{i},u=q-x,v=v{(i+5)%24}-x,ch=(q-L(q))/(.06+L(q));
aa+=clamp(ch,-.75,.75);bb+=min(abs(ch),.75);cc+=clamp((.15-q)*8.,0.,1.);
vec3 d=abs(cross(u,v));u=abs(u);v=abs(v);
ang=max(ang,max(max(d.x,d.y),d.z)/(.05+(max(max(u.x,u.y),u.z)+max(max(v.x,v.y),v.z))));
}}
"""
        pre+="f[4]=aa/8.;f[5]=bb/8.;f[6]=cc/12.;g=clamp((ang-.011)*100.,0.,1.);dark*=clamp((L(tap(q+ivec2(30,0)))-L(v10))*7.-1.,0.,1.);\n"
    def layer(module,n,src,dst,relu=True):
        lines=[]
        for i,(w,b) in enumerate(zip(module.weight.detach().numpy(),module.bias.detach().numpy())):
            text=number(b)
            for j in range(0,len(w),n):
                vec=','.join(map(number,w[j:j+n]))
                text+=f'+dot({src}[{j//n}],vec{n}({vec}))'
            lines.append(text)
        if relu:
            z=f'vec4 {dst}[{len(lines)//4}];\n'
            return z+''.join(f'{dst}[{i//4}]=max(vec4(0),vec4('+','.join(lines[i:i+4])+'));\n' for i in range(0,len(lines),4))
        return lines
    pre+=layer(m.a,3,'f','h1')+layer(m.b,4,'h1','h2')
    dl,=layer(m.light,4,'h2','',False)
    red,blue=layer(m.color,4,'h2','',False)
    s,t=map(number,m.cast.weight.detach().numpy()[0])
    if vk:pre+='saveLayers(h1,h2);\n'
    return pre+f'''float dl=g*({dl})+(1.-g)*(dip*({s})+dark*({t}));
float red=g*({red}),blue=g*({blue});
return vec3(dl)+vec3(red,-(.2126*red+.0722*blue)/.7152,blue);
}}
'''

def specialize(m,c,gl,bridge):
    c=(HERE/'transport.cpp').read_text().replace('DIRECTIONS',','.join('{%d,%d}'%v for v in FAR+NEAR))
    if m.version>=9:
        c=unique(c,'            const float* p=m.p.data();',(HERE/'pool.cpp').read_text()+'            const float* p=m.p.data();')
    bridge=unique(bridge,'draw<int(m.w/4)||attach<int(m.w/4)||samples<int(m.w/4+1)','draw<1||attach<1||samples<1')
    gl=unique(gl,'g=m.version==3?0:m.w/4','g=0')
    i=gl.index('inline std::string gen(')
    j=gl.index('struct Guard')
    code='''inline std::string fast_shader(const Model&){return R"LNR(#version 330 compatibility
uniform sampler2D X;
layout(location=0)out vec4 Y;
vec3 lin(vec3 u){return mix(u/12.92,pow((u+.055)/1.055,vec3(2.4)),greaterThan(u,vec3(.04045)));}
vec3 enc(vec3 u){return mix(12.92*u,1.055*pow(u,vec3(1./2.4))-.055,greaterThan(u,vec3(.0031308)));}
vec3 tap(ivec2 p){return lin(texelFetch(X,clamp(p,ivec2(0),textureSize(X,0)-1),0).rgb);}
'''+fragment(m)+'''
void main(){
    ivec2 q=ivec2(gl_FragCoord.xy);
    vec4 raw=texelFetch(X,q,0);
    vec3 x=lin(raw.rgb);
    Y=vec4(enc(clamp(x+response(q,x),0.,1.)),raw.a);
}
)LNR";}
'''
    gl=gl[:i]+code+gl[j:]
    gl=unique(gl,'g?gen(m,i):fast_shader(m)','fast_shader(m)')
    if m.version in (13,14):
        import adapt
        c=adapt.cpp(c)
        if m.version==14:
            import projection
            c=projection.cpp(c)
        gl,bridge=adapt.glsl(m,gl,bridge)
    return c,gl,bridge
