#include "model.h"
#include <iostream>
using Floats=std::vector<float>;
int main(int argc,char**argv) try {
    if(argc!=4 && argc!=5) throw std::runtime_error("g2cpu MODEL W H [layers] < RGB32F > RGB32F");
    const g2::Model m(argv[1]);
    int w=std::stoi(argv[2]),h=std::stoi(argv[3]),c=m.w;
    if(w<1||h<1||w>4096||h>4096||w*h>4096*2160) throw std::runtime_error("size");
    int n=w*h;
    Floats x(n*3),y(n*3),a(m.version==2?n*c:0),b(m.version==2?n*c:0);
    auto write=[](const Floats& v){if(!std::cout.write((const char*)v.data(),v.size()*4)) throw std::runtime_error("write");};
    unsigned count=0;
    while(std::cin.peek()!=EOF){
        if(!std::cin.read((char*)x.data(),n*12))throw std::runtime_error("short frame");
        for(float v:x)if(!(v>=0&&v<=1))throw std::runtime_error("not linear SDR");
        const auto* p=m.p.data();
        if(m.version==3){
            if(argc==5){a.resize(n*24);b.resize(n*3);}
            for(int j=0;j<h;++j)for(int i=0;i<w;++i)for(int ch=0;ch<3;++ch){
                int k=(j*w+i)*3+ch;
                float l=x[i?k-3:k],r=x[i<w-1?k+3:k],t=x[j?k-w*3:k],v=x[j<h-1?k+w*3:k];
                float d=.25f*(l+r+t+v)-x[k];
                float f=std::abs(l-r)+std::abs(t-v),q=std::abs((l+r)-(t+v));
                float g=p[40];
                for(int o=0;o<8;++o){
                    float hidden=std::max(0.f,p[o*3]*std::abs(d)+p[o*3+1]*f+p[o*3+2]*q+p[24+o]);
                    if(argc==5)a[k*8+o]=hidden;
                    g+=p[32+o]*hidden;
                }
                g=std::clamp(g,0.f,1.f);
                if(argc==5)b[k]=g;
                y[k]=g*d;
            }
        }else{
        auto conv=[&](const Floats& src,Floats& dst,int in,int out,int k){
            auto bias=p+in*out*k*k;
            for(int j=0;j<h;++j)for(int i=0;i<w;++i)for(int o=0;o<out;++o){
                float v=bias[o];
                const float* kernel=p+o*in*k*k;
                for(int f=0;f<in;++f)for(int u=0;u<k;++u)for(int z=0;z<k;++z){
                    int px=std::clamp(i+z-k/2,0,w-1),py=std::clamp(j+u-k/2,0,h-1);
                    v+=src[(py*w+px)*in+f]*(*kernel++);
                }
                dst[(j*w+i)*out+o]=k==1?v:std::max(v,0.f);
            }
            p=bias+out;
        };
        conv(x,a,3,c,3); conv(a,b,c,c,3); conv(b,y,c,3,1);
        }
        if(argc==5){write(a);write(b);write(y);}
        for(int i=0;i<3*n;++i)y[i]=std::clamp(y[i]+x[i],0.f,1.f);
        write(y);++count;
    }
    if(!count)throw std::runtime_error("empty input");
    return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<"\n";return 1;}
