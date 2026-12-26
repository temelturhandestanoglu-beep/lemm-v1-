// Paired step, flash and disocclusion probes. Same 6-frame pixel cohort at every age.
// lab.inc is generated like koruma/pan.cpp with its paintLab renamed paintBase.
#include <array>
#include <cmath>
#include "lab.inc"
namespace {
static_assert(W==384 && H==216 && Length==12);
enum Event { walk30, walk60, rise, fall, flash5, flash6 };
constexpr const char* surfaceNames[]={"dark","mid","colour"};
constexpr const char* eventNames[]={"walk30","walk60","rise","fall","flash5","flash6"};
int surface=0, eventID=0;
bool moving(){return eventID<=walk60;}
int onset(){return eventID==flash5?5:6;}
void selectScene(int s,int e){
    surface=s;eventID=e;Run=eventID==walk60?9:18;
    kind=4; // run() must not replace surrogate answers on uncovered pixels
}
using Colour=std::array<int,3>;
Colour tile(int x,int y){
    int grain=(13*x+7*y)%11, weave=((x/8+y/7)&1)*9;
    int line=(x%53<3||y%37<2)?24:0;
    if(surface==0){
        int v=9+x/36+weave+grain+line;
        return {v,v+3,v+6};
    }
    if(surface==1){
        int v=76+(x+2*y)/18+grain+weave+line;
        return {v+10,v+3,v};
    }
    const bool warm=((x/32+y/23)&1)!=0;
    return {(warm?174:33)+grain+line,(warm?51:117)+weave+line,(warm?38:168)+grain+weave};
}
bool affected(int x,int y,int t){
    if(moving())return runner(x,y,t);
    return t<onset()&&(eventID<=fall||t>=onset()-2);
}
Colour sceneAt(int x,int y,int t,bool event){
    auto rgb=tile(x,y);
    if(!event||!affected(x,y,t))return rgb;
    if(moving())return {240,17+((x-Run*t+256)/5+y/6)%2*25,216};
    for(auto& v:rgb){
        if(eventID==rise)v=2*v/5;                     // dark prehistory -> target
        else if(eventID==fall)v=(v+255)/2;           // bright prehistory -> target
        else v=(v+3*245)/4;                          // two bright frames -> target
    }
    return rgb;
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned i,bool event){
    drawRun(c,m,z,i,event&&moving()); // matching motion, depth and alpha, no foreground for light
    for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
        auto p=sceneAt(x,y,int(i),event);
        auto* target=c.mapped+y*c.pitch+4*x;
        for(int k=0;k<3;k++)target[k]=uint8_t(p[k]);
    }
}
struct Pixel {int index,start;};
std::vector<Pixel> cohort(){
    std::vector<Pixel> mask;
    for(int y=margin;y<int(H)-margin;++y)for(int x=margin;x<int(W)-margin;++x){
        int t=onset();
        if(moving()){
            // First truly uncovered frame only. Exclude a two-pixel silhouette and late observations.
            int last=-1;
            for(int u=0;u<int(Length);++u)if(runner(x,y,u))last=u;
            t=last+1;
            if(last<0||t+5>=int(Length)||runner(x,y,t,2))continue;
        }
        mask.push_back({3*(int(W)*y+x),t});
    }
    require(mask.size()>1000,"missing six-frame cohort");
    return mask;
}
void verifyPair(const Played& event,const Played& bare){
    long changed=0;
    for(int t=0;t<int(Length);++t){
        require(bare.shown[t]==bare.shown[0],"control not stationary");
        for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
            int j=3*(int(W)*y+x);
            bool different=false;
            for(int k=0;k<3;k++)different|=event.shown[t][j+k]!=bare.shown[t][j+k];
            require(different==affected(x,y,t),"scene does not match event mask");
            changed+=different;
        }
    }
    require(changed>0,"empty event");
}
struct Error {
    long n=0,ab=0;
    double sq=0;
    void add(int x){n++;ab+=std::abs(x);sq+=double(x)*x;}
    double mae() const {return n?double(ab)/n:0.;}
    double rms() const {return n?std::sqrt(sq/n):0.;}
};
struct Measure {
    Error first,first3,all,last3,age[6],temporal,wallDt,quiet,chroma,scene,control,residual;
    std::array<long,256> histogram{};
    long pixels=0,above=0;
    int peak=0;
    void sample(int a,const std::array<int,3>& e,const std::array<int,3>& previous,
                const std::array<int,3>& wall,const std::array<int,3>& ds,const std::array<int,3>& dc){
        int worst=0;
        for(int k=0;k<3;++k){
            const int d=e[k];
            worst=std::max(worst,std::abs(d));
            if(!a)first.add(d);
            (a<3?first3:last3).add(d);
            all.add(d);age[a].add(d);
            if(a){temporal.add(d-previous[k]);wallDt.add(wall[k]);}
            scene.add(ds[k]);control.add(dc[k]);residual.add(ds[k]-dc[k]);
        }
        chroma.add(e[0]-e[1]);chroma.add(e[2]-e[1]);
        histogram[worst]++;peak=std::max(peak,worst);above+=worst>2;pixels++;
    }
    int p99() const {
        long total=0;
        for(int k=0;k<256;k++){total+=histogram[k];if(total*100>=pixels*99)return k;}
        return -1;
    }
    double worstAge() const {
        double m=0;
        for(const auto& x:age)m=std::max(m,x.mae());
        return m;
    }
};
void assess(const std::vector<Pixel>& mask,const std::string& name,const Played& a,const Played& b,
            const Played& ref,const Played& bare){
    Measure r;
    for(auto [j,start]:mask){
        Colour prev{};
        for(int u=0;u<6;u++){
            int t=start+u;
            Colour err{},wall{},ds{},dc{};
            for(int k=0;k<3;k++){
                int i=j+k;
                require(a.shown[t][i]==b.shown[t][i],"unpaired source");
                err[k]=int(a.rgb[t][i])-b.rgb[t][i];
                wall[k]=int(b.rgb[t][i])-b.rgb[t-1][i];
                ds[k]=int(a.rgb[t][i])-ref.rgb[t][i];
                dc[k]=int(b.rgb[t][i])-bare.rgb[t][i];
            }
            r.sample(u,err,prev,wall,ds,dc);prev=err;
        }
    }
    if(moving())for(int t=1;t<int(Length);t++)for(int y=margin;y<int(H)-margin;y++)
        for(int x=330;x<int(W)-margin;x++)for(int k=0;k<3;k++){
            int j=3*(y*int(W)+x)+k;
            require(a.shown[t][j]==b.shown[t][j],"control mismatch");
            r.quiet.add(int(a.rgb[t][j])-b.rgb[t][j]);
        }
    long n=long(mask.size());
    require(r.first.n==3*n && r.first3.n==9*n && r.last3.n==9*n && r.all.n==18*n &&
            r.temporal.n==15*n && r.pixels==6*n && bool(r.quiet.n)==moving(),"invalid count");
#ifdef SADE_LIGHT_AGES
    std::cout<<"AAGE "<<surfaceNames[surface]<<" "<<eventNames[eventID]<<" "<<name;
    for(const auto& one:r.age)std::cout<<" "<<one.mae();
    std::cout<<std::endl;
#endif
    std::cout<<"AROW "<<surfaceNames[surface]<<" "<<eventNames[eventID]<<" "<<name
             <<" "<<changes(ref,a)<<" "<<changes(bare,b)<<" "<<n
             <<" "<<r.first.mae()<<" "<<r.first3.mae()<<" "<<r.all.mae()<<" "<<r.last3.mae()
             <<" "<<r.all.rms()<<" "<<r.peak<<" "<<r.p99()<<" "<<double(r.above)/r.pixels
             <<" "<<r.temporal.rms()<<" "<<r.wallDt.rms()<<" "<<r.quiet.rms()<<" "<<r.quiet.n
             <<" "<<r.chroma.rms()<<" "<<r.scene.mae()<<" "<<r.control.mae()<<" "<<r.residual.mae()
             <<" "<<r.worstAge()<<std::endl;
}
void selfCheck(){
    for(int s=0;s<3;s++)for(int e=0;e<6;e++){
        selectScene(s,e);
        for(auto [j,t]:cohort()){
            int x=j/3%W,y=j/3/W;
            require(t>0 && t+5<int(Length) && affected(x,y,t-1),"bad first frame");
            for(int a=0;a<6;a++){
                auto rgb=sceneAt(x,y,t+a,true);
                require(rgb==sceneAt(x,y,t+a,false),"pair differs after reveal");
                for(auto v:rgb)require(v>=0&&v<=255,"range");
            }
        }
    }
    Measure v;
    Colour prev{};
    for(int a=0;a<6;a++){
        Colour current{a?0:6,0,0};
        v.sample(a,current,prev,{},{},{});prev=current;
    }
    require(v.first.mae()==2 && v.first3.mae()==2./3 && v.all.mae()==1./3 &&
            v.last3.mae()==0 && v.temporal.n==15 && v.temporal.sq==36 &&
            v.peak==6 && v.p99()==6 && v.worstAge()==2 && v.above==1,"metric check");
    std::cout<<"ACHECK 18 paired cohorts and metrics passed"<<std::endl;
}
std::string methodName(std::string path){
    std::filesystem::path p(path);
    if(!p.has_filename())p=p.parent_path();
    std::string s=p.filename().string();
    if(s.ends_with("_clean"))s.resize(s.size()-6);
    require(!s.empty() && s.find_first_of(" \t\r\n")==std::string::npos,"bad method name");
    return s;
}
}
int main(int argc,char**argv) try {
    if(argc==2 && std::string(argv[1])=="--self-check"){selfCheck();return 0;}
    require(argc==7,"net V3 hybrid candidate1 candidate2 candidate3");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    const std::string names[]={"V3","hybrid",methodName(argv[4]),methodName(argv[5]),methodName(argv[6])};
    for(int i=1;i<5;i++)for(int j=0;j<i;j++)require(names[i]!=names[j],"duplicate label");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    int frames=0;
    std::cout<<"AFIELDS surface event method delta_scene delta_control pixels first first3 first6 last3 rms6 peak p99 area2 temporal wall_dt quiet quiet_n chroma scene_mae control_mae residual_mae worst_age"<<std::endl;
    for(int unit=0;unit<20;unit++){
        int power=unit<18?3:unit-17;
        if(unit<18)selectScene(unit/6,unit%6);
        else if(power==1)selectScene(2,walk30);else selectScene(0,flash6);
        auto mask=cohort();
        auto trial=[&](int id,bool front){
            frames+=Length;
            return run(gpu,net,tap,argv[id+2],power,front,moving());
        };
        auto ref=trial(0,true),bare=trial(0,false);
        verifyPair(ref,bare);
        for(int id=0;id<5;id++){
            Played scene,wall;
            if(id){scene=trial(id,true);wall=trial(id,false);equalInputs(ref,scene);equalInputs(bare,wall);}
            const Played& a=id?scene:ref;
            const Played& b=id?wall:bare;
            if(power==3)assess(mask,names[id],a,b,ref,bare);
            else require(!changes(ref,a)&&!changes(bare,b),"changed endpoint");
        }
        if(power!=3)std::cout<<"ALOCK "<<power<<" "<<surfaceNames[surface]<<" "<<eventNames[eventID]<<" 4 0"<<std::endl;
    }
    require(frames==2400,"coverage");
    std::cout<<"ADONE "<<frames<<" frames 18 scenes 2 locked"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
