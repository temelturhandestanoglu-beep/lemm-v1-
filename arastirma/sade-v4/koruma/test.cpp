// The fixture and its known age masks come from arastirma/sade-v4/lab/test.cpp.
// Only the candidate shader pair changes. The network is a deterministic surrogate.
#include "lab.inc"
int main(int argc, char** argv) try {
    require(argc==7, "net V3 raw risk calm both");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false); Surrogate net(gpu,argv[1]); Tap tap(gpu); ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    const char* label[]={"V3","raw","risk","calm","both"};
    long moved[5]={},wallMoved[5]={},activeFrames[5]={},activeClips[5]={};
    int scenes=0,locked=0,frames=0;
    for(kind=0;kind<8;++kind) for(int hz:{30,60}) {
        if(kind>=4 && hz!=30)continue;
        Run=540/hz; // constant speed for a given runner
        for(int power:{1,2,3}) {
            // Include both endpoint locks for a moving subject and a flash.
            if(power!=3 && !((kind==3||kind==5)&&hz==30))continue;
            const bool depth=kind==3;
            auto v=run(gpu,net,tap,argv[2],power,true,depth);
            auto bare=run(gpu,net,tap,argv[2],power,false,depth);
            frames+=2*Length;
            if(power==3)++scenes;else ++locked;
            for(int id=0;id<5;++id){
                Played alt,empty;
                if(id){
                    alt=run(gpu,net,tap,argv[2+id],power,true,depth);
                    empty=run(gpu,net,tap,argv[2+id],power,false,depth);
                    frames+=2*Length;
                    equalInputs(v,alt);equalInputs(bare,empty);
                }
                const auto& a=id?alt:v;
                const auto& b=id?empty:bare;
                long delta=changes(v,a), bg=changes(bare,b);
                if(power!=3){require(!delta&&!bg,"locked endpoint modified");continue;}
                moved[id]+=delta;wallMoved[id]+=bg;
                activeClips[id]+=delta+bg>0;
                int affected=0;
                Stat amplitude,early,late,staticDrift;
                for(int t=0;t<int(Length);++t){
                    long n=0;
                    for(size_t k=0;k<a.rgb[t].size();++k){
                        const int d=int(a.rgb[t][k])-v.rgb[t][k];
                        n+=d!=0 || b.rgb[t][k]!=bare.rgb[t][k];
                        amplitude.add(d);
                        // Group by frame parity only. This is not a measured network slot value.
                        (t%2?late:early).add(d);
                        if(t>=6) staticDrift.add(int(b.rgb[t][k])-b.rgb[t-1][k]);
                    }
                    affected+=n>0;
                }
                activeFrames[id]+=affected;
                std::cout<<"KROW "<<kind<<' '<<hz<<' '<<label[id]<<' '<<delta<<' '<<bg<<' '<<affected;
                score(a,b).print();
                std::cout<<' '<<amplitude.mean()<<' '<<early.mean()<<' '<<late.mean()<<' '<<staticDrift.mean()<<std::endl;
            }
        }
    }
    require(scenes==12 && locked==4 && frames==1920,"coverage");
    for(int i=1;i<5;++i) {
        std::cout<<"KACTIVE "<<label[i]<<' '<<moved[i]<<' '<<wallMoved[i]<<' '<<activeFrames[i]<<' '<<activeClips[i]
                 <<(activeClips[i]?" observed":" INACTIVE_NO_EVIDENCE")<<std::endl;
    }
    std::cout<<"KDONE "<<frames<<" frames "<<scenes<<" scenes "<<locked<<" protected V3 and four variants"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
