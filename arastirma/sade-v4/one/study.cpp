#include "direct.hpp"
static bool route=false;
#include "lab.inc"
int main(int argc,char** argv) try {
    require(argc==3,"net V3");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0"); option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    int checked=0,clips=0;long diff=0;
    for(int id=0;id<8;++id){
        kind=id;Run=18;
        for(bool gaps:{false,true}){
            Setup s{"route",true,gaps,unsigned(id%2),false,id<4?5:id==4?3:id==5?2:5};
            if(id==4||id==5)s.style=0;
            auto playMode=[&](Rule rule,float power,bool direct){
                route=direct;++clips;
                return play(gpu,net,tap,argv[2],std::vector<Choice>(Length,{rule,power}),0,Length,s);
            };
            for(float x:{1.f,1.01f,2.f,3.f}){
                auto ref=playMode(x==1.f?Real:V3,x,false);
                auto attempt=playMode(V3,x,true);
                equalInputs(ref,attempt);
                require(changes(ref,attempt)==0,"wrong picture or other endpoints affected");
                checked+=Length;
                if(x==1.f){
                    for(const auto& call:attempt.inputs)require(call.size()==1,"direct call missing");
                    auto baseline=playMode(V3,1,false);
                    diff+=changes(baseline,attempt);
                    std::cout<<"DIRECT "<<id<<' '<<gaps<<' '<<changes(baseline,attempt)<<" channels";
                    if(id==4)std::cout<<" pan "<<flicker(baseline,1)<<' '<<flicker(attempt,1);
                    if(id<4){
                        s.wall=4;
                        auto bareV3=playMode(V3,1,false),bareDirect=playMode(V3,1,true);
                        std::cout<<" original";score(baseline,bareV3).print();
                        std::cout<<" direct";score(attempt,bareDirect).print();
                        s.wall=5;
                    }
                    std::cout<<std::endl;
                }
            }
        }
    }
    require(diff>0,"negative control did not detect any differences");
    // Compare toggling the new rule to changing methods explicitly, including a rapid switch.
    long extra=0,restartDelta=0,vsV3=0;
    for(int period:{1,3,5})for(bool gaps:{false,true}){
        Setup s{"switch",true,gaps,0,false,0};
        std::vector<Choice> p,q;
        constexpr float cycle[]={1.f,2.f,1.f,3.f,1.f,1.01f};
        for(unsigned i=0;i<N;++i){
            float v=cycle[(i/period)%6];
            p.push_back({V3,v});q.push_back({v==1.f?Real:V3,v});
        }
        route=false;auto v3=play(gpu,net,tap,argv[2],p,0,N,s);
        auto ref=play(gpu,net,tap,argv[2],q,0,N,s);
        route=true;auto switched=play(gpu,net,tap,argv[2],p,0,N,s);
        equalInputs(ref,switched);require(!changes(ref,switched),"switch mismatch");
        int calls=0,base=0,positive=0,restarts=0,baseResets=0,off=0;
        for(unsigned i=0;i<N;++i){
            const int n=int(switched.inputs[i].size()),old=int(v3.inputs[i].size());
            calls+=n;base+=old;positive+=n>old;
            for(bool r:switched.restarts[i])restarts+=r;
            for(bool r:v3.restarts[i])baseResets+=r;
            if(p[i].strength!=1.f && switched.rgb[i]!=v3.rgb[i])++off;
        }
        extra+=positive;restartDelta+=restarts-baseResets;vsV3+=off;checked+=N;
        std::cout<<"SWITCH "<<period<<' '<<gaps<<" calls "<<base<<' '<<calls<<" spikes "<<positive
                 <<" resets "<<baseResets<<' '<<restarts<<" offEndpoint "<<off<<std::endl;
    }
    std::cout<<"VERIFIED "<<checked<<" compared, "<<clips*Length+18*N<<" rendered, "<<extra
             <<" frames with more calls, "<<restartDelta<<" reset delta, "<<vsV3<<" changed above one"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
