#include <cmath>
#include "lab.inc"
namespace {
double speed;
double off(int t){ return speed*(std::min(t,4)-std::clamp(t-6,0,4)); }
bool panel(double x,int y) {
    return y>=27 && y<=188 && x>=53 && x<350 && std::fmod(x-53.,72.)<19.;
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned i,bool front){
    int t=int(i); double dx=t?off(t)-off(t-1):0.;
    for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
        bool covered=front&&panel(x+.5,y);
        double u=x+off(t);
        double wave=std::cos(.24*u-.16*y), edge=std::pow(.5+.5*std::cos(.255*u+.03*y),24.);
        double tone[3]={98+33*wave+46*edge,123+38*std::cos(.18*u+.21*y)-13*edge,135+26*std::sin(.55*u+.15*y)+35*edge};
        uint8_t col[4]={225,48,17,255};
        if(!covered)for(int j=0;j<3;++j)col[j]=uint8_t(std::lround(tone[j]));
        _Float16 mv[2]={static_cast<_Float16>(covered?0.:dx),0};
        float depth=covered?.22f:.79f;
        std::memcpy(c.mapped+y*c.pitch+x*4,col,4);
        std::memcpy(m.mapped+y*m.pitch+x*4,mv,4);
        std::memcpy(z.mapped+y*z.pitch+x*4,&depth,4);
    }
}
struct RMS {
    double sum=0;long n=0;
    void add(double v){sum+=v*v;++n;}
    double value() const {return n?std::sqrt(sum/n):0.;}
};
}
int main(int argc,char**argv) try {
    require(argc==7,"net V3 raw blend axis soft");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false); Surrogate net(gpu,argv[1]); Tap tap(gpu); ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    kind=4; // no artificial network dropout. paintLab above controls every colour and motion.
    const char* label[]={"V3","raw","blend","axis","soft"};
    int frames=0;
    for(double v:{.125,.25,.375,.5,.625,.75,1.,2.}){
        speed=v;
        auto base=run(gpu,net,tap,argv[2],3,true,true);
        auto wall=run(gpu,net,tap,argv[2],3,false,true);
        auto ref=run(gpu,net,tap,argv[2],2,false,false,Real);
        frames+=3*Length;
        require(wall.shown==ref.shown,"wrong real pair");
        for(int j=0;j<5;j++) {
            Played f,e;
            if(j){
                f=run(gpu,net,tap,argv[2+j],3,true,true);
                e=run(gpu,net,tap,argv[2+j],3,false,true);
                equalInputs(base,f);equalInputs(wall,e);frames+=2*Length;
            }
            const auto& a=j?f:base;
            const auto& b=j?e:wall;
            RMS temp,stop,frame,control,opened,band,above,during;
            auto diff=[&](int t,int i){return int(b.rgb[t][i])-int(ref.rgb[t][i]);};
            for(int t=2;t<int(Length);++t){
                double dx=off(t)-off(t-1);
                int shift=int(std::floor(dx));double p=dx-shift;
                for(int y=18;y<int(H)-18;++y)for(int x=18;x<int(W)-18;++x){
                    bool clear=!panel(x+.5,y),exposed=false,near=false;
                    for(int u=1;u<=3 && u<=t;u++)exposed|=panel(x+.5+off(t-u)-off(t),y);
                    for(int u=-6;u<=6;u++)near|=panel(x+.5+u,y);
                    int mx=0;
                    for(int k=0;k<3;++k) {
                        int i=3*(y*int(W)+x)+k, i0=i+3*shift;
                        double d=diff(t,i)-(1-p)*diff(t-1,i0)-p*diff(t-1,i0+3);
                        temp.add(d);frame.add(diff(t,i));
                        if(t==5||t==6||t==7||t==11)stop.add(d);else during.add(d);
                        int v=int(a.rgb[t][i])-int(b.rgb[t][i]);
                        if(clear && exposed){opened.add(v);mx=std::max(mx,std::abs(v));}
                        if(clear && near)band.add(v);
                        if(clear && !near && !exposed)control.add(v);
                    }
                    if(clear && exposed)above.add(mx>2?1:0);
                }
            }
            require(temp.n && stop.n && during.n && band.n && control.n && (v<.25||opened.n),"missing coverage");
            std::cout<<"PROW "<<v<<" "<<label[j]<<" "<<changes(base,a)<<" "<<changes(wall,b)<<" "<<temp.value()<<" "<<stop.value()<<" "<<during.value()<<" "<<frame.value()<<" "<<band.value()<<" "<<control.value()<<" "<<opened.value()<<" "<<above.sum<<" "<<above.n<<std::endl;
        }
    }
    require(frames==1056,"pan count");
    std::cout<<"PDONE "<<frames<<" frames"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
