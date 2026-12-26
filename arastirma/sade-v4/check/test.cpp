#include "lab.inc"
namespace {
struct Check {
    long total=0, affected=0, better=0, worse=0, before=0, after=0, exact=0, high=0, tint=0;
    void add(const Image& base,const Image& x,const Image& ref){
        require(x.size()==ref.size() && x.size()==base.size(),"invalid image length");
        for(size_t j=0;j<x.size();++j){
            ++total;
            int old=int(base[j])-int(ref[j]), now=int(x[j])-int(ref[j]);
            before+=std::abs(old);after+=std::abs(now);
            if(base[j]==x[j])continue;
            ++affected;better+=std::abs(old)>std::abs(now);worse+=std::abs(old)<std::abs(now);
            exact+=now==0;high=std::max(long(std::abs(now)-std::abs(old)),high);
        }
        for(size_t j=0;j<x.size();j+=3)for(int k:{0,2}){
            int target=int(ref[j+k])-ref[j+1];
            tint+=std::abs(x[j+k]-x[j+1]-target)>std::abs(base[j+k]-base[j+1]-target);
        }
    }
    void print()const{
        std::cout<<' '<<total<<' '<<affected<<' '<<better<<' '<<worse<<' '<<before<<' '<<after
                 <<' '<<exact<<' '<<high<<' '<<tint;
    }
};
}
int main(int argc,char** argv) try {
    require(argc==5,"net V3 C E");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    int frames=0,records=0;
    for(kind=4;kind<24;++kind)for(unsigned style:{0u,1u}){
        Run=18;Setup s{"check",false,false,style,false,5};
        auto get=[&](const char* folder, Rule rule){
            frames+=Length;
            return play(gpu,net,tap,folder,std::vector<Choice>(Length,{rule,1.f}),0,Length,s);
        };
        auto ref=get(argv[2],Real),v=get(argv[2],V3);
        require(v.shown==ref.shown,"unmatched input");
        for(int i=0;i<int(Length);++i)
            require(v.version[i]==3 && ref.version[i]==0 && ref.inputs[i].size()==1 &&
                    v.inputs[i].size()==(i?1u:2u),"mode or count changed");
        for(int shift=0;shift<2;++shift){
            auto u=get(argv[3+shift],V3);
            equalInputs(v,u);
            Check stats[4];
            int end=effectOff(kind);
            for(int t=0;t<int(Length);++t)
                stats[t<end-2?0:t<end?1:t==end?2:3].add(v.rgb[t],u.rgb[t],ref.rgb[t]);
            std::cout<<"PROBE "<<kind<<' '<<style<<' '<<(shift?"E":"C");
            for(const auto& m:stats)m.print();
            std::cout<<std::endl;++records;
        }
    }
    std::cout<<"CHECKED "<<frames<<" frames "<<records<<" records"<<std::endl;
    return 0;
}catch(const std::exception& ex){std::cerr<<"ERROR "<<ex.what()<<std::endl;return 1;}
