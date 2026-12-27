// A new local probe, never pooled with archived CI controls. Render both mates.
#include "lab.inc"
namespace {
constexpr int xt[]={47,61,78,101,132,163,179,179,179,166,139,109};
constexpr int yt[]={43,49,56,67,83,105,118,118,118,112,101,85};
static_assert(Length==12);
bool cover(int x,int y,int i) {
    int a=x-xt[i], b=y-yt[i];
    if (std::abs(b)>34 || std::abs(2*a+b)>43) return false;
    // asymmetric slot and three one-pixel diagonal openings
    if ((b<7 && b>-16 && 2*a+b>4) || (a-b==1||a-b==-8||a-b==-16)) return false;
    return true;
}
void paintLab(Frame& c,Frame& m,Frame& d,unsigned i,bool object){
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        const bool fg=object&&cover(x,y,i);
        const int L=6+(x+2*y)/23;
        int v=(kind&1)?(L+((x/3+y/5)%2)*17+((x-2*y+540)%37==4)*122):L;
        uint8_t rgb[4]={uint8_t(fg?213:v+5),uint8_t(fg?38:v),uint8_t(fg?153:v+2),255};
        int dx=fg&&i?xt[i-1]-xt[i]:0,dy=fg&&i?yt[i-1]-yt[i]:0;
        if(kind>=2&&i&&fg&&((x+2*y)%5)<2){dx=0;dy=0;}
        const _Float16 mv[2]={_Float16(dx),_Float16(dy)};
        float z=fg?.21f:.83f;
        std::memcpy(c.mapped+y*c.pitch+4*x,rgb,4);
        std::memcpy(m.mapped+y*m.pitch+4*x,mv,4);
        std::memcpy(d.mapped+y*d.pitch+4*x,&z,4);
    }
}
struct Err {
    long n=0,total=0,area=0;
    int peak=-1,frame=-1,X=-1,Y=-1;
    void add(int t,int x,int y,int v){
        require(v>=0,"negative value");
        ++n;total+=v;area+=v>2;
        if(v>peak){peak=v;frame=t;X=x;Y=y;}
    }
    void print(){
        require(n>0,"empty mask");
        std::cout<<" "<<n<<" "<<total<<" "<<area<<" "<<peak<<" "<<frame<<" "<<X<<" "<<Y;
    }
};
void measure(const Played& a,const Played& empty,const Played& v3){
    Err age[3],quiet,flicker,stable,stopped;
    long jumps=0;
    for(int t=1;t<int(Length);++t)for(int y=5;y<int(H)-5;++y)for(int x=5;x<int(W)-5;++x){
        if(cover(x,y,t))continue;
        const int j=3*(y*int(W)+x);
        int last=t-1;
        while(last>=0&&!cover(x,y,last))--last;
        int u=t-last;
        auto delta=[&](int s,int k){return int(a.rgb[s][j+k])-int(empty.rgb[s][j+k]);};
        auto chroma=[&](const Played& p){
            int rg=0,gb=0;
            for(int k=0;k<3;k++){
                int diff=int(p.rgb[t][j+k])-int(p.rgb[t-1][j+k]);
                if(k==0)rg+=diff;
                else if(k==1){rg-=diff;gb-=diff;}
                else gb+=diff;
            }
            return std::max(abs(rg),abs(gb));
        };
        for(int k=0;k<3;k++){
            require(a.shown[t][j+k]==empty.shown[t][j+k],"wall mask changed");
            int e=abs(delta(t,k));
            if(last<0)quiet.add(t,x,y,e);
            else if(u<=3)age[u-1].add(t,x,y,e);
            if(u>1&&last>=0&&u<=3)flicker.add(t,x,y,abs(delta(t,k)-delta(t-1,k)));
            if(t==7||t==8)stopped.add(t,x,y,abs(delta(t,k)-delta(t-1,k)));
        }
        if(!cover(x,y,t-1)&&chroma(v3)==0){
            int h=chroma(a);
            stable.add(t,x,y,h);jumps+=h>1;
        }
    }
    for(auto& r:age)r.print();
    quiet.print();flicker.print();stable.print();stopped.print();
    std::cout<<" "<<jumps<<std::endl;
}
}
int main(int argc,char** argv)try {
    require(argc>=4,"net V3 and candidates required");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    for(kind=0;kind<4;kind++){
        auto playClip=[&](const char* path,bool front){
            Setup s{"Diagonal",true,false,0,false,front?5:4,false};
            auto a=play(gpu,net,tap,path,std::vector<Choice>(Length,{V3,3.f}),0,Length,s);
            for(int i=0;i<int(Length);++i)require(a.version[i]==3&&a.inputs[i].size()==(i?1u:2u),"variant changed dispatch");
            return a;
        };
        auto ref=playClip(argv[2],true),empty=playClip(argv[2],false);
        std::cout<<"DROW "<<kind<<" 0";measure(ref,empty,ref);
        for(int i=3;i<argc;++i){
            auto a=playClip(argv[i],true),b=playClip(argv[i],false);
            equalInputs(ref,a);equalInputs(empty,b);
            require(changes(ref,a)>0,"variant absent");
            std::cout<<"DROW "<<kind<<" "<<i-2;measure(a,b,ref);
        }
    }
    std::cout<<"DDONE "<<(argc-2)*8*Length<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
