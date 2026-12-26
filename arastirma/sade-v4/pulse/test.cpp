#include "active.inc"
// Compare the same input pixels against V3 exposed since frame 0.
// Also compare the recovery to the never-exposed V3 on fresh held-out clips.
struct Delta{
    long old=0,now=0,worse=0,better=0,affected=0,colOld=0,colNew=0,oldArea=0,newArea=0,hud=0;
    int peak1=0,peak2=0;
    void compareFrame(const Image& v,const Image& a,const Image& target){
        for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
            int i=(y*int(W)+x)*3;
            bool fixed=(kind>=38 && ((x>97 && x<104) || (y>127 && y<136))) ||
                       (kind>=20 && kind<22 && x>100 && x<157 && y>70 && y<120) ||
                       (kind>=12 && kind<14 && x>=int(W)*2/3) ||
                       (kind>=14 && kind<16 && x>=int(W)*3/4) ||
                       (kind>=30 && kind<32 && x>=int(W)/2);
            int u=0,w=0;
            for(int k=0;k<3;++k){
                int e=std::abs(v[i+k]-target[i+k]),f=std::abs(a[i+k]-target[i+k]);
                u=std::max(e,u);w=std::max(f,w);
                old+=e;now+=f;worse+=f>e;better+=f<e;affected+=a[i+k]!=v[i+k];hud+=fixed && a[i+k]!=v[i+k];
                if(k!=1){
                    int goal=target[i+k]-target[i+1];
                    colOld+=std::abs(v[i+k]-v[i+1]-goal);
                    colNew+=std::abs(a[i+k]-a[i+1]-goal);
                }
            }
            peak1=std::max(peak1,u);peak2=std::max(peak2,w);oldArea+=u>2;newArea+=w>2;
        }
    }
    void dump()const{
        std::cout<<' '<<old<<' '<<now<<' '<<worse<<' '<<better<<' '<<affected<<' '<<colOld<<' '<<colNew
                 <<' '<<oldArea<<' '<<newArea<<' '<<peak1<<' '<<peak2<<' '<<hud;
    }
};
int main(int argc,char** argv)try{
    require(argc==5,"net V3 F G");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    int frames=0,records=0;
    for(kind=4;kind<40;++kind)for(int power:{2,3}){
        Run=18;int end=effectOff(kind);
        auto get=[&](const char* path,bool light){
            frames+=Length;
            return run(gpu,net,tap,path,power,light,false);
        };
        settled=true;auto lit=get(argv[2],true);
        settled=false;auto ref=get(argv[2],false),v=get(argv[2],true);
        for(int t=0;t<int(Length);t++)
            require(v.shown[t]==((t>=end-2&&t<end)?lit:ref).shown[t],"unmatched source content");
        for(int id=0;id<2;++id){
            auto u=get(argv[id+3],true);
            equalInputs(v,u);
            Delta changes[3];
            for(int t=0;t<int(Length);t++){
                if(t<end-2 || t>end)require(u.rgb[t]==v.rgb[t],"unrelated frame changed");
                else changes[t-end+2].compareFrame(v.rgb[t],u.rgb[t],(t==end?ref:lit).rgb[t]);
            }
            std::cout<<"PULSE "<<kind<<' '<<power<<' '<<(id?"G":"F");
            for(const auto& z:changes)z.dump();
            std::cout<<std::endl;
            ++records;
        }
    }
    std::cout<<"PULSED "<<frames<<" frames "<<records<<" records"<<std::endl;
    return 0;
}catch(const std::exception& ex){std::cerr<<"ERROR "<<ex.what()<<std::endl;return 1;}
