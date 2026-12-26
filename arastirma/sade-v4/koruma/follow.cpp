// The fixture and its known age masks come from arastirma/sade-v4/lab/test.cpp.
// Only the candidate shader pair changes. The network is a deterministic surrogate.
#include "lab.inc"
int main(int argc, char** argv) try {
    require(argc==7, "net V3 raw full center blend");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false); Surrogate net(gpu,argv[1]); Tap tap(gpu); ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    const char* label[]={"V3","raw","full","center","blend"};
    long moved[5]={},wallMoved[5]={},activeFrames[5]={},activeClips[5]={};
    int scenes=0,locked=0,frames=0;
    for(int intact=0;intact<2;++intact) for(kind=0;kind<8;++kind) for(int hz:{30,45,60,90}) {
        if(kind>=4 && hz!=30)continue;
        if(intact && (kind<1 || kind>=4 || (hz!=30&&hz!=60)))continue;
        Run=540/hz; // constant speed for a given runner
        for(int power:{1,2,3}) {
            // Include both endpoint locks for a moving subject and a flash.
            if(intact && power!=3)continue;
            if(power!=3 && !((kind==3||kind==5)&&hz==30))continue;
            const bool depth=kind==3;
            auto trial=[&](Gpu& gpu,Surrogate& net,Tap& tap,const char* path,int power,bool front,bool depth){
                if(!intact)return run(gpu,net,tap,path,power,front,depth);
                Setup setup{"V4",depth,false,0,false,front?5:4,false};
                auto p=play(gpu,net,tap,path,std::vector<Choice>(Length,{V3,float(power)}),0,Length,setup);
                for(int i=0;i<int(Length);++i)require(p.version[i]==3u && p.inputs[i].size()==(i?1u:2u),"intact call count");
                return p;
            };
            auto v=trial(gpu,net,tap,argv[2],power,true,depth);
            auto bare=trial(gpu,net,tap,argv[2],power,false,depth);
            frames+=2*Length;
            if(power==3)++scenes;else ++locked;
            for(int id=0;id<5;++id){
                Played alt,empty;
                if(id){
                    alt=trial(gpu,net,tap,argv[2+id],power,true,depth);
                    empty=trial(gpu,net,tap,argv[2+id],power,false,depth);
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
                Stat fgChange,bgChange,difference,tail4to7,step4to7;
                for(int t=1;t<int(Length);++t) {
                    int since=t-effectOff(kind);
                    if(kind>=4 && (since<0||since>5))continue;
                    for(int y=margin;y<int(H)-margin;y++)for(int x=margin;x<int(W)-margin;x++){
                        if(kind<4){
                            if(runner(x,y,t,2))continue;
                            bool open=false;
                            for(int j=1;j<=tail && j<=t;j++)if(runner(x,y,t-j))open=true;
                            if(!open){
                                bool later=false;
                                for(int j=4;j<=7 && j<=t;j++)if(runner(x,y,t-j))later=true;
                                if(later)for(int j=(y*int(W)+x)*3,k=j;k<j+3;k++){
                                    int df=int(a.rgb[t][k])-b.rgb[t][k], prev=int(a.rgb[t-1][k])-b.rgb[t-1][k];
                                    tail4to7.add(df);step4to7.add(df-prev);
                                }
                                continue;
                            }
                        }
                        for(int j=(y*int(W)+x)*3,k=j;k<j+3;k++){
                            int df=int(a.rgb[t][k])-v.rgb[t][k], db=int(b.rgb[t][k])-bare.rgb[t][k];
                            fgChange.add(df);bgChange.add(db);difference.add(df-db);
                        }
                    }
                }
                auto stats=score(a,b);
                require(fgChange.n==stats.trail.n,"different diagnostic mask");
                std::cout<<"KROW "<<kind<<' '<<hz<<' '<<label[id]<<' '<<delta<<' '<<bg<<' '<<affected;
                stats.print();
                std::cout<<' '<<amplitude.mean()<<' '<<early.mean()<<' '<<late.mean()<<' '<<staticDrift.mean()<<' '<<fgChange.mean()<<' '<<bgChange.mean()<<' '<<difference.mean()<<' '<<tail4to7.mean()<<' '<<step4to7.mean()<<' '<<tail4to7.n<<' '<<intact<<std::endl;
            }
        }
    }
    require(scenes==26 && locked==4 && frames==3600,"coverage");
    for(int i=1;i<5;++i) {
        std::cout<<"KACTIVE "<<label[i]<<' '<<moved[i]<<' '<<wallMoved[i]<<' '<<activeFrames[i]<<' '<<activeClips[i]
                 <<(activeClips[i]?" observed":" INACTIVE_NO_EVIDENCE")<<std::endl;
    }
    std::cout<<"KDONE "<<frames<<" frames "<<scenes<<" scenes "<<locked<<" protected V3 and four variants"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
