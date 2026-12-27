// One moving footprint, no candidate. Matched coordinates in every clip.
#include "lab.inc"
namespace {
static_assert(W==384 && H==216 && Length==12);
constexpr int speeds=12;
int scene, pattern, shade;
bool covers(int x,int y,int t) {
    const int left=54+speeds*t;
    if(x<left || x>=left+80 || y<48 || y>=168)return false;
    const bool strip=(y-48)%12>=4 && (y-48)%12<8;
    return pattern==0 || (pattern==1?strip:!strip);
}
void paintLab(Frame& c,Frame& m,Frame& d,unsigned i,bool object){
    require(object,"expected moving footprint");
    for(int y=0;y<int(H);++y)for(int x=0;x<int(W);++x){
        const bool inside=covers(x,y,i), front=inside && scene<2;
        int v=inside?shade:0;
        uint8_t rgb[4]={uint8_t(48-v),uint8_t(44-v),uint8_t(40-v),255};
        const _Float16 mv[2]={_Float16(front && i?-speeds:0),0};
        float z=front?.21f:.83f;
        std::memcpy(c.mapped+y*c.pitch+4*x,rgb,4);
        std::memcpy(m.mapped+y*m.pitch+4*x,mv,4);
        std::memcpy(d.mapped+y*d.pitch+4*x,&z,4);
    }
}
void inspect(const Played& ref,const Played& obs) {
    // Within each band the four +/-4 diagonals change together. Skip top/bottom bands.
    std::string codes;
    for(int t=1;t<int(Length);++t)for(int y=60;y<156;++y){
        if((y-48)%12<4 || (y-48)%12>=8)continue;
        for(int x=54+speeds*(t-1)+4;x<54+speeds*(t-1)+8;++x){
            auto check=[&](int X,int Y,bool was){
                require(covers(X,Y,t-1)==was && !covers(X,Y,t),"geometry");
                int j=3*(Y*int(W)+X);
                for(int k=0;k<3;k++) {
                    require(ref.shown[t][j+k]==48-4*k,"current centre");
                    require(ref.shown[t-1][j+k]==48-4*k-(was?shade:0),"previous centre");
                }
            };
            check(x,y,pattern!=2);
            for(int dx:{-4,4})for(int dy:{-4,4})check(x+dx,y+dy,pattern!=1);
            int j=3*(y*int(W)+x);
            for(int c=0;c<3;++c){
                int v=obs.rgb[t][j+c];
                require(v%17==0 && v>=136,"missing or corrupted diagnostic");
                codes+="0123456789abcdef"[v/17];
            }
        }
    }
    std::cout<<"CONTACT "<<scene<<" "<<pattern<<" "<<shade<<" "<<codes<<std::endl;
}
}
int main(int argc,char** argv)try{
    require(argc==4,"net V3 and probe required");
    option("NR_RENODX_ROBUST","1"); option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0"); option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu; gpu.open(false);
    VkPhysicalDeviceProperties properties{};
    vkGetPhysicalDeviceProperties(gpu.physical,&properties);
    require(properties.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU,"local CPU Vulkan only");
    std::cout<<"DEVICE "<<properties.deviceName<<" / "<<properties.driverVersion<<std::endl;
    Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    for(pattern=0;pattern<3;pattern++)for(int darkness:{0,1,20}){
        shade=darkness;
        Clip expected;
        for(scene=0;scene<4;scene++){
            auto replay=[&](const char* path){
                Setup s{"Contact",scene%2==0,false,0,false,5,false};
                auto p=play(gpu,net,tap,path,std::vector<Choice>(Length,{V3,3.f}),0,Length,s);
                for(int i=0;i<int(Length);++i)
                    require(p.version[i]==3 && p.inputs[i].size()==(i?1u:2u),"unexpected variant");
                return p;
            };
            auto ref=replay(argv[2]),obs=replay(argv[3]);
            if(!scene)expected=ref.shown;
            require(expected==ref.shown,"input RGB changed across guides");
            equalInputs(ref,obs);
            require(changes(ref,obs)>0,"probe absent");
            inspect(ref,obs);
        }
    }
    std::cout<<"CDONE "<<3*3*4*Length*2<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
