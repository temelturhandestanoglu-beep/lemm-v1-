#include "model.h"
#include <iostream>
#include <array>
using V=std::array<float,3>;
using std::min;
using std::max;
using std::clamp;
using std::abs;
float lum(V a){return .2126f*a[0]+.7152f*a[1]+.0722f*a[2];}
float spread(V a){return *std::max_element(a.begin(),a.end())-*std::min_element(a.begin(),a.end());}
constexpr int dirs[20][2]={DIRECTIONS};
int main(int argc,char**argv) try{
    if (argc!=4&&argc!=5)throw std::runtime_error("cpu MODEL W H [layers]");
    g2::Model m(argv[1]);
    int w=std::stoi(argv[2]),h=std::stoi(argv[3]);
    if(w<1||h<1||w>4096||h>4096||w*h>4096*2160)throw std::runtime_error("shape");
    int n=w*h,c=m.w;
    std::vector<V> src(n),out(n),delta(n);
    std::vector<float> first(n*c),second(n*c);
    auto write=[](const auto& a){if(!std::cout.write((const char*)a.data(),sizeof(a[0])*a.size()))throw std::runtime_error("write");};
    int frames=0;
    while(std::cin.peek()!=EOF){
        if(!std::cin.read((char*)src.data(),12*n))throw std::runtime_error("short");
        for(auto x:src)for(float f:x)if(!(f>=0&&f<=1))throw std::runtime_error("linear RGB");
        for(int j=0;j<h;j++)for(int i=0;i<w;i++){
            int idx=j*w+i;
            auto tap=[&](int x,int y){return src[clamp(y+j,0,h-1)*w+clamp(x+i,0,w-1)];};
            auto x=src[idx];
            V taps[20];
            float f[24]={},l=lum(x),area=0,purity=0;
            for(int k=0;k<20;k++){
                auto& a=taps[k];
                a=tap(dirs[k][0],dirs[k][1]);
                if(k<16)purity+=spread(a);
                for(int t=0;t<3;t++)if(k<16)f[t+12]+=a[t]/16;
                else{
                    float d=a[t]-x[t];
                    f[t+6]+=1.5f*min(abs(d),.16f);
                    f[t+9]+=2*clamp(d,-.075f,.075f);
                }
            }
            float far=lum({f[12],f[13],f[14]});
            for(int t=0;t<3;t++){
                f[t]=x[t];
                f[t+3]=(x[t]-l)/(.06f+l);
                f[t+15]=(f[t+12]-far)*3;
                for(int k=0;k<16;k++){
                    auto a=taps[k],b=taps[(k+5)%16];
                    f[t+18]+=.25f*abs(a[t]-f[t+12]);
                    int u=(t+1)%3;
                    area=max(area,abs((a[t]-x[t])*(b[u]-x[u])-(a[u]-x[u])*(b[t]-x[t])));
                }
                for(int dx:{-6,6,-12,12,-18,18}){
                    float q=1;
                    for(int dy=-1;dy<=2;dy++)q=min(q,tap(dx,dy)[t]);
                    f[t+21]=max(f[t+21],q);
                }
            }
            auto sat=[](float a){return clamp(a,0.f,1.f);};
            float g=m.version==2?1:sat((area-.014f)*64);
            float gray=sat(1-80*spread(x)),v=lum(taps[10]);
            float dip=max(0.f,min(l,lum(taps[8]))-lum(taps[0]))*gray;
            float dark=max(0.f,l-v)*gray*sat(1-v*6);
            if(m.version>=5){
                float level=min(min(lum(tap(2,0)),lum(tap(4,0))),lum(taps[0]));
                dip=max(0.f,l-level)*gray*sat((lum(taps[8])-level)*7-1)*sat(1-40*purity);
                dark*=sat(1-40*purity);
            }
            const float* p=m.p.data();
            auto layer=[&](float* a,float* b,int in,int count,bool relu){
                for(int o=0;o<count;o++){
                    float sum=p[in*count+o];
                    for(int k=0;k<in;k++)sum+=a[k]*p[in*o+k];
                    b[o]=relu?max(sum,0.f):sum;
                }
                p+=(in+1)*count;
            };
            float* a=&first[idx*c],*b=&second[idx*c];
            layer(f,a,24,c,true);
            layer(a,b,c,c,true);
            float dl,dc[2];
            layer(b,&dl,c,1,false);
            layer(b,dc,c,2,false);
            dl=g*dl+(p[0]*dip+p[1]*dark)*(1-g);
            float red=dc[0]*g,blue=dc[1]*g;
            delta[idx]={dl+red,dl-(.2126f*red+.0722f*blue)/.7152f,dl+blue};
            for(int t=0;t<3;t++)out[idx][t]=sat(x[t]+delta[idx][t]);
        }
        if(argc==5){write(first);write(second);write(delta);}
        write(out);
        ++frames;
    }
    if(!frames)throw std::runtime_error("no frames");
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
