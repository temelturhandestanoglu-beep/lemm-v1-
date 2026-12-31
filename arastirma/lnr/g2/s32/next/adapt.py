"""Generate the frame reduction and both experts from the same verified LNG3 payload."""
from package32 import unique

def cpp(c):
    c=unique(c,'        for(int j=0;j<h;j++)for(int i=0;i<w;i++){','''
        const float* params=m.p.data()+2554;
        double total[16]={};
        for(int j=0;j<32;j++)for(int i=0;i<32;i++){
            V a=src[((2*j+1)*h/64)*w+(2*i+1)*w/64];
            float l=lum(a);
            for(int k=0;k<16;k++){
                float f=params[96+k];
                for(int z=0;z<3;z++){
                    f+=params[6*k+z]*a[z]+params[6*k+z+3]*(a[z]-l)/(.06f+l);
                }
                total[k]+=max(0.f,f);
            }
        }
        float ratio=.5f+params[128];
        for(int i=0;i<16;i++)ratio+=float(total[i]/1024)*params[112+i];
        ratio=clamp(ratio,0.f,1.f);
        for(int j=0;j<h;j++)for(int i=0;i<w;i++){''')
    start=c.index('            float* a=&first')
    end=c.index('            for(int t=0;t<3;t++)out')
    return c[:start]+'''            V hats[2];
            for(int j=0;j<2;j++){
                float* a=&first[idx*c+j*24],*b=&second[idx*c+j*24];
                layer(f,a,24,24,true);
                layer(a,b,24,24,true);
                float dl,dc[2];
                layer(b,&dl,24,1,false);
                layer(b,dc,24,2,false);
                dl=g*dl+(p[0]*dip+p[1]*dark)*(1-g);
                p+=2;
                float red=dc[0]*g,blue=dc[1]*g;
                hats[j]={dl+red,dl-(.2126f*red+.0722f*blue)/.7152f,dl+blue};
            }
            for(int k=0;k<3;k++)delta[idx][k]=hats[1][k]+(hats[0][k]-hats[1][k])*ratio;
''' +c[end:]

def meter(m,vk):
    from deploy import number
    y='j' if vk else '31-j'
    code='float radiometry(ivec2 size){float stat[16],err[16]; for(int k=0;k<16;k++){stat[k]=0.;err[k]=0.;}\n'
    code+='for(int j=0;j<32;++j)for(int i=0;i<32;++i){ivec2 p=((2*ivec2(i,j)+1)*size)/64;'
    if not vk:code+='p.y=size.y-1-p.y;'
    code+='vec3 a=tap(p);float l=dot(a,vec3(.2126,.7152,.0722));vec3 c=(a-l)/(.06+l);float v[16];\n'
    for k,(w,b) in enumerate(zip(m.measure.proj.weight.detach().numpy(),m.measure.proj.bias.detach().numpy())):
        code+=f'v[{k}]=max(0.,({number(b)})+dot(a,vec3('+','.join(map(number,w[:3]))+'))+dot(c,vec3('+','.join(map(number,w[3:]))+')));\n'
    code+='for(int k=0;k<16;k++){float v0=v[k]-err[k],sum=stat[k]+v0;err[k]=(sum-stat[k])-v0;stat[k]=sum;}}\n'
    code+='float ans=.5+('+number(m.measure.meter.bias.detach().item())+');\n'
    for k,t in enumerate(m.measure.meter.weight.detach().numpy()[0]):
        code+=f'ans+=stat[{k}]*({number(t)})/1024.;\n'
    return code+'return clamp(ans,0.,1.);}\n'

def response(m,vk):
    from deploy import fragment
    p=fragment(m.direct,False)
    q=fragment(m.film,False)
    pre=p[:p.index('vec4 h1[')]
    code=pre+'vec3 d0,d1;'
    if vk:code+='vec4 saved1[12],saved2[12];'
    for i,s in enumerate((p,q)):
        text=s[s.index('vec4 h1['):].replace('return vec3(dl)',f'd{i}=vec3(dl)')
        if vk:
            text=text[:text.rindex('}')]+f'for(int k=0;k<6;k++){{saved1[{6*i}+k]=h1[k];saved2[{6*i}+k]=h2[k];}}}}\n'
        code+='{'+text
    if vk:code+='saveLayers(saved1,saved2);return d1+(d0-d1)*weight[0];}\n'
    else:code+='return d1+(d0-d1)*texelFetch(A[0],ivec2(0),0).r;}\n'
    if vk:
        import re
        code=re.sub(r'tap\(q\+ivec2\((-?\d+),(-?\d+)\)\)',lambda a:'tap(q+ivec2('+a[1]+','+str(-int(a[2]))+'))',code)
        return meter(m,True)+code
    return 'uniform sampler2D A[1];\n'+code

def glsl(m,gl,bridge):
    g=gl.index('inline std::string fast_shader')
    part=gl[g:gl.index('uniform sampler2D A[1];',g)].replace('fast_shader','meter_shader')
    gl=gl[:g]+part+meter(m,False)+'''void main(){Y=vec4(radiometry(textureSize(X,0)),0.,0.,1.);}
)LNR";}
'''+gl[g:]
    gl=unique(gl,'g=0;id=m.id','g=1;id=m.id')
    gl=unique(gl,'program(fast_shader(m))','program(i?fast_shader(m):meter_shader(m))')
    gl=unique(gl,'GL_RGBA8,w,h,0','GL_RGBA8,j?1:w,j?1:h,0')
    gl=unique(gl,'glUseProgram(stages[step]);','glViewport(0,0,step?width:1,step?height:1);glUseProgram(stages[step]);')
    return gl,unique(bridge,'samples<1','samples<2')
