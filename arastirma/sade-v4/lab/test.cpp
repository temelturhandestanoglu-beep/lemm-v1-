// Run with the real RenoDX host + shaders, never claim an NR or hardware result.
#include <map>
#include <memory>
#include "stage.inc"
#include <iostream>
#include <iomanip>
namespace {
constexpr int tail = 3;
constexpr int margin = 5;
constexpr int effectOff(int type) { return type%2 ? 5 : 6; }
void paintLab(Frame& c, Frame& m, Frame& z, unsigned i, bool object) {
    const int t=int(i), off=effectOff(kind);
    const bool flash=kind>=4 && object && t>=off-2 && t<off;
    drawRun(c,m,z,i,object && kind<4);
    for(int y=0;y<int(H);++y) for(int x=0;x<int(W);++x) {
        auto* p=c.mapped+y*c.pitch+x*4;
        const bool fg=object && kind<4 && runner(x,y,t);
        if(fg) {
            if(kind==3) {p[0]=221;p[1]=72;p[2]=31;}
            continue;
        }
        const int weave=((x/8+y/7)&1)*8;
        const int v=kind==0? 16+x/32 : kind==1? 42+weave+int(x>155)*24 :
                    kind==2? 9+weave+((x%67)<3?145:0) :
                    kind==3? 35+int(y>104)*45+((x*13+y*31)%15) :
                    55+weave+((x*19+y*5)%25);
        int rgb[3]={v+2,v+3,v};
        for(int k=0;k<3;++k) {
            if(flash) rgb[k]=kind<6 ? (v+3*239)/4 : (v+(k?18:238))/2;
            p[k]=uint8_t(rgb[k]);
        }
    }
}
Played run(Gpu& gpu,Surrogate& net,Tap& tap,const char* path,int val,bool front,bool depth,Rule r=V3){
    Setup s{"V4",depth,false,0,false,front?5:4,front && kind<4 && kind!=0};
    auto p=play(gpu,net,tap,path,std::vector<Choice>(Length,{r,float(val)}),0,Length,s);
    for(int i=0;i<int(Length);++i){
        require(p.version[i]==(r==Real?0u:3u),"unexpected fallback");
        require(p.inputs[i].size()==(r==Real?unsigned(val):i?1u:2u),"call count changed");
    }
    return p;
}
void equalInputs(const Played& a,const Played& b){
    require(a.inputs==b.inputs && a.restarts==b.restarts && a.shown==b.shown && a.version==b.version,"input, reset, version or game RGB changed");
}
struct Stat {
    double sum=0; long n=0;
    void add(double x){sum+=std::abs(x);++n;}
    double mean()const{return n?sum/double(n):0.;}
};
struct Stats {
    Stat trail,area,control,step,fluct,chroma,detail,near1,near2,ages[3];
    int peak=0;
    void print()const{
        for(auto v:{trail.mean(),area.mean(),control.mean(),step.mean(),fluct.mean(),chroma.mean(),detail.mean(),
                    near1.mean(),near2.mean(),ages[0].mean(),ages[1].mean(),ages[2].mean()})std::cout<<' '<<v;
        std::cout<<' '<<peak<<' '<<trail.n<<' '<<control.n;
    }
};
Stats score(const Played& a,const Played& empty){
    Stats r;
    for(int t=1;t<int(Length);++t){
        const int since=t-effectOff(kind);
        if(kind>=4 && (since<0||since>5))continue;
        for(int y=margin;y<int(H)-margin;++y) for(int x=margin;x<int(W)-margin;++x){
            if(kind<4 && runner(x,y,t,2))continue;
            int age=0;
            if(kind<4)for(int u=t-1;u>=0;--u)if(runner(x,y,u)){age=t-u;break;}
            int j=(y*int(W)+x)*3;
            auto diff=[&](int frame,int k){return int(a.rgb[frame][k])-empty.rgb[frame][k];};
            if(kind<4 && age==0) {
                if(x>RunFrom+Run*t+14*S && x<RunFrom+Run*t+14*S+Run*tail && std::abs(y-FigureY)<18*S)
                    for(int k=0;k<3;k++)r.control.add(diff(t,j+k));
                continue;
            }
            if(age>tail)continue;
            int mx=0;
            for(int k=0;k<3;++k){
                const int d=diff(t,j+k);
                r.trail.add(d); mx=std::max(mx,std::abs(d));
                if(age)r.ages[age-1].add(d);
                if(kind>=4 && since==0)r.near1.add(d);
                if(kind>=4 && since==1)r.near2.add(d);
                if((kind<4 && age>=2)||(kind>=4 && since>=1))r.fluct.add(d-diff(t-1,j+k));
                if(kind<4 && age && !runner(x-1,y,t-age))r.step.add(d-diff(t,j-3+k));
                r.detail.add(int(a.rgb[t][j+k])-a.rgb[t][j+k-3]);
            }
            r.area.add(mx>2); r.peak=std::max(r.peak,mx);
            r.chroma.add(diff(t,j)-diff(t,j+1)); r.chroma.add(diff(t,j+2)-diff(t,j+1));
        }
    }
    require(r.trail.n>0 && (kind>=4 || (r.control.n>0 && r.step.n>0 && r.fluct.n>0)),"empty mask");
    return r;
}
long changes(const Played& v,const Played& w){
    long n=0;
    for(size_t i=0;i<v.rgb.size();i++)for(size_t j=0;j<v.rgb[i].size();j++)n+=v.rgb[i][j]!=w.rgb[i][j];
    return n;
}
}
int main(int argc,char** argv) try {
    require(argc==5,"net V3 A B");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    long moved[2]={0,0};int clips=0;
    for(kind=0;kind<8;kind++) for(int hz:{30,45,60,90}){
        if(kind>=4 && hz!=30)continue; // static effect, equal in frame time, no camera motion
        Run=540/hz; // same speed across all four render rates
        for(int power:{1,2,3}){
            bool guides=(kind==3);
            auto v=run(gpu,net,tap,argv[2],power,true,guides);
            auto wall=run(gpu,net,tap,argv[2],power,false,guides);
            clips+=2;
            if(power==1){
                const auto real=run(gpu,net,tap,argv[2],1,true,guides,Real);++clips;
                Stat err[2]; for(int t=1;t<int(Length);++t)for(size_t j=0;j<real.rgb[t].size();++j)
                    err[t%2].add(int(v.rgb[t][j])-real.rgb[t][j]);
                std::cout<<"ONE "<<kind<<' '<<hz<<' '<<err[0].mean()<<' '<<err[1].mean()<<' '<<changes(v,real)<<std::endl;
            }
            std::cout<<"ROW "<<kind<<' '<<hz<<' '<<power<<" V3 0"; score(v,wall).print();std::cout<<std::endl;
            for(int id=0;id<2;id++){
                const auto u=run(gpu,net,tap,argv[3+id],power,true,guides);
                const auto bare=run(gpu,net,tap,argv[3+id],power,false,guides);clips+=2;
                equalInputs(v,u);equalInputs(wall,bare);
                const long delta=changes(v,u)+changes(wall,bare);
                if(power==1 || (id==0 && power==2)) require(!delta,"locked endpoint modified");
                moved[id]+=delta;
                std::cout<<"ROW "<<kind<<' '<<hz<<' '<<power<<' '<<(id?"B":"A")<<' '<<delta;
                score(u,bare).print();std::cout<<std::endl;
            }
        }
    }
    std::cout<<"DONE clips "<<clips<<" frames "<<clips*Length<<" changed "<<moved[0]<<' '<<moved[1]<<std::endl;
    return 0; // zero changes = no evidence for that hypothesis, handled by the independent grader
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
