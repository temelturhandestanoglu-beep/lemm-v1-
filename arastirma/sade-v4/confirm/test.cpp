#include "lab.inc"
struct Check {
    long changed=0,bad=0,notExact=0,protectedValues=0,edges=0,edgeWorse=0,blockWorse=0,oldTotal=0,newTotal=0;
    int peak=0;
    void examine(const Played& v,const Played& u,const Played& target){
        for(int t=0;t<int(Length);++t){
            const auto &a=v.rgb[t],&b=u.rgb[t],&r=target.rgb[t];
            for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
                bool shield=kind<42 ? (x>=315 && x<=325) :
                           kind<44 ? (y>99 && y<106) || (x%255==127) :
                           kind<46 ? (x-323)*(x-323)+(y-123)*(y-123)<40*40 : false;
                int i=(y*W+x)*3;
                bool changedHere=a[i]!=b[i]||a[i+1]!=b[i+1]||a[i+2]!=b[i+2];
                for(int j=i;j<i+3;++j){
                    int d1=int(a[j])-r[j],d2=int(b[j])-r[j];
                    oldTotal+=std::abs(d1);newTotal+=std::abs(d2);
                    if(a[j]!=b[j]){
                        ++changed;bad+=std::abs(d2)>std::abs(d1);notExact+=d2!=0;
                        protectedValues+=shield;
                    }
                }
                for(int k:{3,3*int(W)}){
                    if((k==3 && x==0)||(k!=3 && y==0))continue;
                    bool changedThen=a[i-k]!=b[i-k]||a[i-k+1]!=b[i-k+1]||a[i-k+2]!=b[i-k+2];
                    if(changedHere==changedThen)continue;
                    ++edges;
                    for(int j=i;j<i+3;++j){
                        int goal=int(r[j])-r[j-k];
                        int h=std::abs(int(b[j])-b[j-k]-goal)-std::abs(int(a[j])-a[j-k]-goal);
                        if(h>0){++edgeWorse;blockWorse+=(k==3?x:y)%16==0;peak=std::max(peak,h);}
                    }
                }
            }
        }
    }
    void print()const{
        std::cout<<' '<<changed<<' '<<bad<<' '<<notExact<<' '<<protectedValues<<' '<<edges
                 <<' '<<edgeWorse<<' '<<blockWorse<<' '<<peak<<' '<<oldTotal<<' '<<newTotal;
    }
};
int main(int argc,char** argv)try{
    require(argc==4,"net V3 J");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    int frames=0,trials=0;long affected=0,locked=0;
    for(kind=40;kind<48;++kind){
        for(int mode:{0,1,2,3,4,5,6}){
            const float power=mode==3?2.f:mode==4?3.f:mode==5?1.5f:mode==6?1.25f:1.f;
            Setup s{"confirm",true,mode==1,unsigned(mode==2),false,5};
            auto get=[&](const char* path,Rule rule){
                frames+=Length;
                return play(gpu,net,tap,path,std::vector<Choice>(Length,{rule,power}),0,Length,s);
            };
            auto v=get(argv[2],V3),u=get(argv[3],V3);
            equalInputs(v,u);
            for(int i=0;i<int(Length);++i)if(!s.dropouts)
                require(v.version[i]==3 && v.inputs[i].size()==(i?1u:2u),"call or mode");
            long d=changes(v,u);
            if((mode>=2&&mode<=5)||kind>=46){require(d==0,"protected path changed");locked+=Length;}
            std::cout<<"GUARD "<<kind<<' '<<mode<<' '<<d;
            if(mode==0||mode==1){
                auto target=get(argv[2],Real);
                require(target.shown==v.shown,"target source mismatch");
                Check r;r.examine(v,u,target);
                require(r.changed==d,"missing changed channels");r.print();affected+=d;
            }
            std::cout<<std::endl;++trials;
        }
    }
    require(affected>0,"inactive");
    std::cout<<"GUARDED "<<frames<<" frames "<<trials<<" records "<<locked<<" protected"<<std::endl;
    return 0;
}catch(const std::exception& ex){std::cerr<<"ERROR "<<ex.what()<<std::endl;return 1;}
