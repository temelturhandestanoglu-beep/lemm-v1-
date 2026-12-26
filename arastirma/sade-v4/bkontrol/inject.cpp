// Paired B read faults, injected only while A is fresh. No history or camera motion is simulated here.
// Compiled against temporary copies of the laboratory fixture and unchanged RenoDX.
#include <array>
#include <cmath>
#include "lab.inc"
namespace {
static_assert(W==384 && H==216 && Length==12);
void paintLab(Frame& c,Frame& m,Frame& z,unsigned,bool) {
    // Hard vertical and horizontal colour boundaries inside both probes, independent of mask edges.
    for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
        const bool warm=(x>=102)^(x>=215)^(y>=106);
        const int wave=int(std::lround(19*std::sin(.18*x-.16*y)+10*std::cos(.36*y+.13*x)));
        const int detail=((17*x+29*y)%13)-6;
        const int weave=((x/7+y/5)&1)*14;
        uint8_t rgb[]={uint8_t((warm?164:55)+wave+detail),
                       uint8_t((warm?78:122)+weave-wave/2+detail),
                       uint8_t((warm?44:170)+weave+wave/2-detail),255};
        const float depth=.77f;
        std::memcpy(c.mapped+y*c.pitch+x*4,rgb,4);
        std::memset(m.mapped+y*m.pitch+x*4,0,4);
        std::memcpy(z.mapped+y*z.pitch+x*4,&depth,4);
    }
}
constexpr const char* masks[]={"strip","patch","inside","edge","spill","outside","hard"};
using Membership=std::array<bool,7>;
Membership regions(int x,int y){
    // Signed Chebyshev distance. Zero at first pixel INSIDE a rectangle.
    auto distance=[&](int lo,int hi){return std::min({x-lo,hi-1-x,y-40,171-y});};
    const int a=distance(96,108), b=distance(180,250), d=std::max(a,b);
    const bool hard=(x==101||x==102||x==214||x==215||y==105||y==106);
    return {a>=0,b>=0,b>=4,d==0,d==-1,d<=-16,d>=0&&hard};
}
struct Measurements {
    long samples=0, changed=0, pixels_gt2=0, abs_error=0, abs_vs_v3=0;
    int peak=0;
    double chroma=0, sq=0, paired_dt=0, clean_dt=0, fault_dt=0;
    long transitions=0;
    void add(int e,int v3,int dc,int df,bool on){
        ++transitions;
        paired_dt+=(df-dc)*(df-dc);
        clean_dt+=dc*dc;
        fault_dt+=df*df;
        if(!on)return;
        ++samples;
        changed+=e!=0;
        abs_error+=std::abs(e);
        abs_vs_v3+=std::abs(v3);
        peak=std::max(peak,std::abs(e));
        sq+=e*e;
    }
    void colour(int r,int g,int b){
        chroma+=(r-g)*(r-g)+(b-g)*(b-g);
    }
    void print(const char* method,const char* mask) const {
        require(samples>0 && transitions==2*samples,"mask coverage");
        std::cout<<"IROW "<<method<<" "<<mask<<" "<<samples<<" "<<changed<<" "
                 <<double(abs_error)/samples<<" "<<std::sqrt(sq/samples)<<" "<<peak<<" "<<pixels_gt2
                 <<" "<<std::sqrt(paired_dt/transitions)<<" "<<std::sqrt(clean_dt/transitions)
                 <<" "<<std::sqrt(fault_dt/transitions)<<" "<<double(abs_vs_v3)/samples<<std::endl;
        std::cout<<"ICOLOR "<<method<<" "<<mask<<" "<<std::sqrt(chroma/(2*(samples/3)))<<std::endl;
    }
};
void check(){
    std::array<long,7> counts{};
    for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x) {
        auto flag=regions(x,y);
        for(size_t k=0;k<flag.size();k++)counts[k]+=flag[k];
    }
    require(counts[0]==12*132 && counts[1]==70*132 && counts[2]==62*124,"interior masks");
    require(counts[3]==2*(12+70+264)-8 && counts[4]==2*(12+70+264)+8,"border masks");
    require(counts[5]==W*H-(42+100)*162 && counts[6]==4*132+2*(12+70)-8,"control masks");
    Measurements r;
    r.colour(-3,1,4);
    require(r.chroma==25,"chroma check");
    r.add(-3,2,1,-2,true);
    r.add(0,0,-1,2,false);
    require(r.samples==1 && r.changed==1 && r.abs_error==3 && r.peak==3 && r.abs_vs_v3==2 &&
            r.sq==9 && r.paired_dt==18 && r.transitions==2 && r.clean_dt==2 && r.fault_dt==8,"metric check");
}
void report(const char* name,const Played& base,const Played& clean,const Played& fault){
    equalInputs(base,clean);
    equalInputs(clean,fault);
    std::array<Measurements,7> results{};
    long changed_b=0;
    int affected_a=0;
    for(int t=1;t<int(Length);++t){
        bool on=t%2==0; // verified by actual pass callback in inject.sh
        if(!on){
            for(size_t i=0;i<clean.rgb[t].size();++i)changed_b+=clean.rgb[t][i]!=fault.rgb[t][i];
        }else affected_a+=clean.rgb[t]!=fault.rgb[t];
        if(t<2)continue; // omit reset and the transition from reset
        for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
            const auto flag=regions(x,y);
            const int index=3*(int(W)*y+x);
            int peak=0;
            for(int i=index;i<index+3;i++){
                int c=clean.rgb[t][i],f=fault.rgb[t][i];
                peak=std::max(peak,std::abs(f-c));
                for(size_t k=0;k<flag.size();++k)if(flag[k])
                    results[k].add(f-c,c-base.rgb[t][i],c-clean.rgb[t-1][i],f-fault.rgb[t-1][i],on);
            }
            if(on){
                auto delta=[&](int k){return int(fault.rgb[t][index+k])-clean.rgb[t][index+k];};
                for(size_t k=0;k<flag.size();++k)if(flag[k]){
                    if(peak>2)++results[k].pixels_gt2;
                    results[k].colour(delta(0),delta(1),delta(2));
                }
            }
        }
    }
    long reset=0;
    for(size_t i=0;i<clean.rgb[0].size();++i)reset+=clean.rgb[0][i]!=fault.rgb[0][i];
    std::cout<<"IACTIVE "<<name<<" "<<changes(base,clean)<<" "<<changes(clean,fault)
             <<" "<<affected_a<<" "<<changed_b<<" "<<reset<<std::endl;
    for(size_t k=0;k<results.size();k++)results[k].print(name,masks[k]);
    require(!changed_b && !reset,"fault reached B or reset");
    if(std::string(name)=="V3")require(affected_a==5 && results[0].changed && results[2].changed,"injection not observed");
}
}
int main(int argc,char**argv) try {
    check();
    if(argc==2&&std::string(argv[1])=="--self-check"){std::cout<<"ICHECK masks and metrics passed\n";return 0;}
    require(argc==12,"net (V3 raw blend spatial balanced) x (clean fault)");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    kind=4; // no artificial dropout or motion
    const char* names[]={"V3","raw","blend","spatial","balanced"};
    int frames=0;
    auto replay=[&](int id,int power,bool fault){
        frames+=Length;
        return run(gpu,net,tap,argv[2+2*id+int(fault)],power,false,false);
    };
    for(int p:{1,2}){
        auto v=replay(0,p,false);
        for(int j=1;j<5;j++){
            auto c=replay(j,p,false);
            equalInputs(v,c);
            require(!changes(v,c),"clean endpoint changed");
        }
        std::cout<<"ILOCK "<<p<<" 4 0"<<std::endl;
    }
    auto base=replay(0,3,false);
    for(int j=0;j<5;j++){
        Played candidate;
        if(j)candidate=replay(j,3,false);
        auto f=replay(j,3,true);
        report(names[j],base,j?candidate:base,f);
    }
    require(frames==240,"frame count");
    std::cout<<"IDONE "<<frames<<" frames"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
