"""Build-time specialization of the unchanged G2 reference and private GL integration."""
from pathlib import Path
import re,hashlib
import package32
from package32 import unique
import radiance as r

def sources(path,label):
    if not re.fullmatch('[a-zA-Z0-9_.-]{1,40}',label):raise ValueError('label')
    m=r.load(path)
    data=r.encode(m)
    sha=hashlib.sha256(data).hexdigest()
    def old(key):return (r.ROOT/key).read_text()
    def replace(s,a,b,t):
        i=s.index(a)
        return s[:i]+t+s[s.index(b,i):]
    pin='''#pragma once
#include <fstream>
#include <cstring>
#include <stdexcept>
#include <vector>
inline constexpr const char* lnr_label="%s";
inline constexpr const char* lnr_sha="%s";
inline constexpr unsigned char lnr_expected[]={
%s};
inline void require_model(const char* file) {
    std::ifstream in(file,std::ios::binary);
    if (!in) throw std::runtime_error("missing model");
    std::vector<unsigned char> data(sizeof(lnr_expected));
    if (!in.read((char*)data.data(),data.size()) || in.peek()!=EOF)
        throw std::runtime_error("model length");
    if (std::memcmp(data.data(),lnr_expected,data.size()))
        throw std::runtime_error("wrong model bytes");
}
'''%(label,sha,',\n'.join(','.join(map(str,data[i:i+32])) for i in range(0,len(data),32)))
    h=old('runtime/model.h').replace('h[5]','h[12]').replace('*)h,20','*)h,48')
    h=replace(h,'bool spatial=', 'p.resize(','''if (h[0]!=0x33474e4c || version!=%d || w!=%d || h[3]!=%d ||
            h[5]!=1 || h[6]!=709 || h[7]!=1 || h[8]!=0 || h[9]!=32 || h[10]!=3 || h[11]!=3)
            throw std::runtime_error("LNG3 layout");
        '''%(m.version,m.w,(len(data)-48)//4))
    bridge=unique(package32.bridge(),'m.version!=2','m.version!='+str(m.version))
    bridge=bridge.replace('m.p.size()*4+20','m.p.size()*4+48').replace('lnr_expected+20','lnr_expected+48')
    bridge=unique(bridge,'capture=capture||target;', '''capture=capture||target||(diagnose&&playCount>=option("G2_MIN",0)&&activity>=duration);''')
    c=old('runtime/cpu.cpp')
    gl=old('game/filter.h')
    if m.version==1:
        c=c.replace('m.version==2?n*c:0','n*c')
        c=replace(c,'if(m.version==3){','auto conv=', '')
        c=replace(c,'conv(b,y,c,3,1);','if(argc==5){write(a);','''for(int j=0;j<n;++j){
            auto head=[&](int off){
                float v=p[off==0?c:(off==c+1?3*c+1:3*c+2)];
                for(int k=0;k<c;k++)v+=p[off+k]*b[j*c+k];
                return v;
            };
            const float* u=&x[3*j];
            float t=std::min(1.f,40.f*(*std::max_element(u,u+3)-*std::min_element(u,u+3)));
            float l=head(0),r=t*head(c+1),blue=t*head(2*c+1);
            y[3*j]=l+r;y[3*j+1]=l-(.2126f*r+.0722f*blue)/.7152f;y[3*j+2]=l+blue;
        }
        ''')
        gl=unique(gl,'bias[4*w+i]','bias[i?4*w+i:2*w]')
        gl=unique(gl,'bias[w+i*w+k]','bias[w+i*w+k+(i?1:0)]')
        gl=unique(gl,');Y=vec4(enc(clamp(lin(x.rgb)+d,0.,1.)),x.a);',
          ');vec3 u=lin(x.rgb);d.yz*=min(1.,40.*(max(max(u.r,u.g),u.b)-min(min(u.r,u.g),u.b)));d=d.xxx+vec3(d.y,-(.2126*d.y+.0722*d.z)/.7152,d.z);Y=vec4(enc(clamp(u+d,0.,1.)),x.a);')
    else:
        from deploy import specialize
        c,gl,bridge=specialize(m,c,gl,bridge)
    return {'game/bridge.cpp':bridge,'game/filter.h':gl,'game/pin.h':pin,
            'runtime/model.h':h,'runtime/cpu.cpp':c,**{k:old(k) for k in ['game/target.h','game/blocks.h']}}
