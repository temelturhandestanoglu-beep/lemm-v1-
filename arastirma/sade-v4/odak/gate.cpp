// Dedicated instrumentation. Binary channels are internal decisions, never the display score.
#include "lab.inc"
int main(int argc,char** argv)try {
    require(argc==5,"expected net, control, diagnostic shader, mode");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    const int mode=std::stoi(argv[4]);
    kind=0;
    for(int hz:{30,45,60,90}){
        Run=540/hz;
        auto control=run(gpu,net,tap,argv[2],3,true,false);
        auto marked=run(gpu,net,tap,argv[3],3,true,false);
        equalInputs(control,marked);
        long count[5][4]={};
        for(int t=1;t<int(Length);t++){
            for(int y=margin;y<int(H)-margin;y++) for(int x=margin;x<int(W)-margin;x++){
                if(runner(x,y,t,2))continue;
                int age=0;
                for(int k=1;k<=tail&&k<=t;++k)if(runner(x,y,t-k)){age=k;break;}
                auto& n=count[age];++n[0];
                for(int c=0;c<3;++c){
                    const int v=marked.rgb[t][(y*int(W)+x)*3+c];
                    require(v==0||v==255,"diagnostic was not binary");
                    n[c+1]+=v==255;
                }
            }
        }
        auto gold=score(control,control);
        require(gold.trail.n==3*(count[1][0]+count[2][0]+count[3][0]),"opening mask mismatch");
        for(int age=0;age<=3;age++){
            auto& n=count[age];
            require(n[0]>0,"empty age");
            if(mode==0)require(n[1]>=n[2]&&n[2]>=n[3],"unexpected predicate order");
            if(mode==1)require(n[1]>=n[3]&&n[2]>=n[3]&&n[1]+n[2]-n[3]<=n[0],"invalid overlap");
            if(mode==2)require(n[1]>=n[2],"invalid age flag");
            std::cout<<"OBS "<<hz<<" "<<age;
            for(long v:n)std::cout<<" "<<v;
            std::cout<<std::endl;
        }
    }
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
