"""Shared local trunk. Intervention controls are offline, absent from game GLSL."""
from package32 import unique

def cpu(c,m):
    c=unique(c,'std::vector<float> gate(n),raw(layers?n:0),features(layers?27*n:0);',
           '''std::vector<float> features(layers?27*n:0);
    std::vector<V> gate(n),raw(layers?n:0),freeRGB(n);
    auto rgb=[](V v){return V{v[0]+v[1],v[0]-(.2126f*v[1]+.0722f*v[2])/.7152f,v[0]+v[2]};};
    const bool split=m.version==19||m.version==21;
    const int width=m.w;''')
    c=c[:c.index('            V hats[2];')]+'''            float a[32],b[32],heads[12];
            layer(f,a,24,width,true);
            layer(a,b,width,width,true);
            layer(b,heads,width,12,false);
            const float shadow=(p[0]*dip+p[1]*dark)*(1-g);
            for(int j=0;j<3;j++){
                float bias=j?0.f:shadow;
                film[idx][j]=heads[j]*g+bias;
                direct[idx][j]=m.version==18?film[idx][j]:heads[j+3]*g+bias;
                freeRGB[idx][j]=m.version>=20&&mode!="nores"&&mode!="nofree"?clamp(heads[9+j],-.1f,.1f)*g:0.f;
                float r=.5f+heads[6+(split?j:0)];
                gate[idx][j]=m.version==18?0.f:sat(r);
                if(layers)raw[idx][j]=r;
            }
            if(layers){
                float* dst=features.data()+27*idx;
                std::copy(f,f+24,dst);
                dst[24]=g;dst[25]=dip;dst[26]=dark;
            }
        }
        auto& chosen=m.version==18?film:gate;
        if(mode=="zero"||(mode=="one"&&m.version!=18)){
            V value{};value.fill(mode=="one"?1.f:0.f);
            std::fill(chosen.begin(),chosen.end(),value);
        }
        if(mode=="mean"){
            double sum[3]={};V value;
            for(auto& v:chosen)for(int j=0;j<3;j++)sum[j]+=v[j];
            for(int j=0;j<3;j++)value[j]=float(sum[j]/n);
            std::fill(chosen.begin(),chosen.end(),value);
        }
        if(mode=="shuffle"){
            std::mt19937 rng(391);
            for(int i=0;i<n-1;++i)std::swap(chosen[i],chosen[i+rng()%(n-i)]);
        }
        for(int i=0;i<n;i++){
            V d;
            for(int j=0;j<3;j++)
                d[j]=film[i][j]+(direct[i][j]-film[i][j])*gate[i][j]+freeRGB[i][j];
            d=rgb(d);
            if(layers){
                delta[i]=d;direct[i]=rgb(direct[i]);film[i]=rgb(film[i]);freeRGB[i]=rgb(freeRGB[i]);
            }
            for(int k=0;k<3;k++){
                float v=src[i][k]+(mode=="off"?0.f:d[k]);
                if(!std::isfinite(v))throw std::runtime_error("nonfinite output");
                if(layers)pre[i][k]=v;
                out[i][k]=clamp(v,0.f,1.f);
            }
        }
        if(layers){write(features);write(direct);write(film);write(raw);write(gate);write(delta);write(pre);}
        write(out);
        if(layers)write(freeRGB);
'''+c[c.index('        ++frames;'):]
    return c

def features():
    from contextnet import NEAR,FAR
    from projection import glsl
    def read(x,y):return f'tap(q+ivec2({x},{-y}))'
    s='''float L(vec3 v){return dot(v,vec3(.2126,.7152,.0722));}
float spread(vec3 v){return max(max(v.r,v.g),v.b)-min(min(v.r,v.g),v.b);}
vec3 rgb(vec3 v){return v.x+vec3(v.y,-(.2126*v.y+.0722*v.z)/.7152,v.z);}
vec3 response(ivec2 q,vec3 x){
float l=L(x),ang=0.,purity=0.;
vec3 a=vec3(0),b=vec3(0),peak=vec3(0),aa=vec3(0),bb=vec3(0),cc=vec3(0);
'''
    for x,y in NEAR:
        s+='{vec3 t='+read(x,y)+'-x;a+=min(abs(t),.16);b+=clamp(t,-.075,.075);}\n'
    around=FAR+[(-24,7),(24,-7),(8,24),(-8,-24),(-23,-17),(23,17),(21,-21),(-21,21)]
    for i,(x,y) in enumerate(around):
        s+=f'vec3 v{i}='+read(x,y)+';\n'
        if i<16:s+=f'purity+=spread(v{i});\n'
    for dx in (-6,6,-12,12,-18,18):
        s+='{vec3 t=v'+str(FAR.index((dx,0)))+';'
        for dy in (-1,1,2):s+='t=min(t,'+read(dx,dy)+');'
        s+='peak=max(peak,t);}\n'
    for i in range(24):
        s+=f'''{{vec3 t=v{i},u=t-x,v=v{(i+5)%24}-x,c=(t-L(t))/(.06+L(t));
aa+=clamp(c,-.75,.75);bb+=min(abs(c),.75);cc+=clamp((.15-t)*8.,0.,1.);
vec3 d=abs(cross(u,v));u=abs(u);v=abs(v);
ang=max(ang,max(max(d.x,d.y),d.z)/(.05+(max(max(u.x,u.y),u.z)+max(max(v.x,v.y),v.z))));
}}
'''
    return glsl(s+'''vec3 f[8]=vec3[8](x,(x-l)/(.06+l),a*1.5,b*2.,vec3(0),bb/8.,cc/12.,peak);
f[4]=aa/8.;
float g=clamp((ang-.011)*100.,0.,1.);
float gray=clamp(1.-80.*spread(x),0.,1.);
float level=min(min(L(tap(q+ivec2(2,0))),L(tap(q+ivec2(4,0)))),L(v0));
float dip=max(0.,l-level)*gray*clamp((L(v8)-level)*7.-1.,0.,1.)*clamp(1.-40.*purity,0.,1.);
float dark=max(0.,l-L(v10))*gray*clamp(1.-L(v10)*6.,0.,1.)*clamp(1.-40.*purity,0.,1.);
dark*=clamp((L(tap(q+ivec2(30,0)))-L(v10))*7.-1.,0.,1.);
''')

def fragment(m,dense):
    from deploy import number
    s=features()
    for layer,src,n,dst in [(m.a,'f',3,'h1'),(m.b,'h1',4,'h2')]:
        rows=dense(layer,src,n)
        s+=f'vec4 {dst}[{m.w//4}];\n'
        for i in range(0,m.w,4):
            s+=f'{dst}[{i//4}]=max(vec4(0),vec4('+','.join(rows[i:i+4])+'));\n'
    rows=dense(m.out,'h2',4)
    for i in range(0,12,3):
        s+=f'vec3 h_{i}=vec3('+','.join(rows[i:i+3])+');\n'
    a,b=map(number,m.cast.weight.detach().numpy()[0])
    s+=f'vec3 c=vec3((dip*({a})+dark*({b}))*(1.-g),0.,0.);\n'
    s+='vec3 film=h_0*g+c;\n'
    s+='vec3 direct='+('film' if m.version==18 else 'h_3*g+c')+';\n'
    s+='vec3 rawGate=.5+'+('h_6' if m.version in (19,21) else 'h_6.xxx')+';\n'
    s+='vec3 gate='+('vec3(0)' if m.version==18 else 'clamp(rawGate,0.,1.)')+';\n'
    s+='vec3 addition='+('clamp(h_9,-.1,.1)*g' if m.version>=20 else 'vec3(0)')+';\n'
    return s+'''vec3 delta=rgb(film+gate*(direct-film)+addition);
#ifdef PIXEL_TRACE
for(int i=0;i<24;i++)values[i]=f[i/3][i%3];
values[24]=g;values[25]=dip;values[26]=dark;
vec3 dr=rgb(direct),fl=rgb(film),ad=rgb(addition);
for(int i=0;i<3;i++){
    values[27+i]=dr[i];values[30+i]=fl[i];values[33+i]=rawGate[i];values[36+i]=gate[i];
    values[39+i]=delta[i];values[42+i]=x[i]+delta[i];values[45+i]=clamp(x[i]+delta[i],0.,1.);
    values[48+i]=ad[i];
}
values[51]=0.;
#endif
return delta;
}
'''
