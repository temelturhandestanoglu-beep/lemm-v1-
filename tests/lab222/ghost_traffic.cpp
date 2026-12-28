// Via ghost_traffic.py only. The CPU texture shim counts Load and RWTexture stores, not physical bandwidth.
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <vector>
#include <slang-cpp-prelude.h>

enum Exit { NoHistory, Outside, Empty, Carry, BadEnd, Mismatch, BadMid, Plane, Witness, Seed, NoAge };
enum Resource { Original, Answer, Flow, Depth, Previous, Output, Next, Resources };
struct Counts
{
    unsigned pixels=0, guides=0, uv=0;
    unsigned conditions[3]{}, taken[3]{}, exits[NoAge+1]{}, hits[Resources]{}, ages[5]{};
    unsigned ends=0, mids=0, witnesses=0;
    void add(const Counts& b)
    {
        pixels+=b.pixels;
        guides+=b.guides;
        uv+=b.uv;
        ends+=b.ends;
        mids+=b.mids;
        witnesses+=b.witnesses;
        for(int i=0;i<3;++i){conditions[i]+=b.conditions[i];taken[i]+=b.taken[i];}
        for(int i=0;i<=NoAge;++i)exits[i]+=b.exits[i];
        for(int i=0;i<Resources;++i)hits[i]+=b.hits[i];
        for(int i=0;i<5;++i)ages[i]+=b.ages[i];
    }
    bool operator==(const Counts&) const=default;
    void print(const char* group) const
    {
        unsigned reads=8*(hits[Original]+hits[Answer]+hits[Previous])+4*(hits[Depth]+hits[Flow]);
        std::printf("%-12s n=%u tex(A/Z/M/P/O)=%u/%u/%u/%u/%u store(out/next)=%u/%u read/write bytes=%u/%u "
                    "end/mid/witness=%u/%u/%u guide=%u uv=%u if(guide/age/main)=%u/%u/%u taken=%u/%u/%u\n",
                    group,pixels,hits[Answer],hits[Depth],hits[Flow],hits[Previous],hits[Original],
                    hits[Output],hits[Next],reads,8*(hits[Output]+hits[Next]),ends,mids,witnesses,guides,uv,
                    conditions[0],conditions[1],conditions[2],taken[0],taken[1],taken[2]);
        std::printf(" exit(noHistory/outside/empty/carry/badEnd/mismatch/badMid/plane/witness/seed/noAge)=");
        for(auto v:exits)std::printf("%u ",v);
        std::printf(" ages=");
        for(auto v:ages)std::printf("%u ",v);
        std::puts("");
    }
};
Counts pixel;
bool probe(unsigned function,bool condition)
{
    ++pixel.conditions[function];
    pixel.taken[function]+=condition;
    return condition;
}
unsigned finish(Exit path,unsigned age)
{
    ++pixel.exits[path];
    assert(age<=4);
    ++pixel.ages[age];
    return age;
}

namespace prior {
#include "before.hpp"
}
namespace current {
#include "after.hpp"
}

using UINT=unsigned;
using HALF=uint16_t;
constexpr UINT width=144,height=56;
HALF XMConvertFloatToHalf(float v){return HALF(f32tof16(v));}

template<class T> struct Texture final : IRWTexture
{
    Resource id;
    unsigned w,h;
    std::vector<T> data;
    Texture(Resource id,unsigned w=width,unsigned h=height):id(id),w(w),h(h),data(w*h){}
    TextureDimensions GetDimensions(int) override
    {
        TextureDimensions d{};
        d.width=w;d.height=h;d.shape=SLANG_TEXTURE_2D;d.numberOfLevels=1;
        return d;
    }
    T& at(unsigned x,unsigned y){assert(x<w && y<h);return data[y*w+x];}
    void Load(const int32_t* p,void* out,size_t n) override
    {
        assert(n==sizeof(T) && id<Output);
        if(id==Depth)
        {
            pixel.ends+=pixel.guides==2;
            pixel.mids+=pixel.guides==3;
        }
        if(id==Previous && pixel.hits[Previous])++pixel.witnesses;
        ++pixel.hits[id];
        std::memcpy(out,&at(p[0],p[1]),n);
    }
    void Sample(SamplerState,const float*,void*,size_t) override {assert(false);}
    void SampleLevel(SamplerState,const float*,float,void*,size_t) override {assert(false);}
    void* refAt(const uint32_t* p) override
    {
        assert(id==Output || id==Next);
        ++pixel.hits[id];
        return &at(p[0],p[1]);
    }
};

struct Frame
{
    UINT width,height,guideWidth,guideHeight,motionWidth,motionHeight;
    float motionScaleX,motionScaleY,jitterX,jitterY;
    bool depthInverted,reset,afterUpscale;
};
enum Group { Static, Moving, Edge, Revealed, Initial, Padding, Direct, Scaled, Stress, All, Groups };
struct Counter
{
    Counts rows[Groups];
    void append(UINT t,UINT x,bool active,bool direct)
    {
        pixel.pixels=1;
        unsigned paths=0;
        for(auto n:pixel.exits)paths+=n;
        assert(paths<=1);
        pixel.exits[NoAge]=1-paths;
        assert(pixel.hits[Answer]==1 && pixel.hits[Output]==1 && pixel.hits[Next]==unsigned(active));
        if(!active)
        {
            assert(!pixel.guides && !pixel.hits[Original] && !pixel.hits[Previous]);
            rows[Padding].add(pixel);
        }
        else
        {
            if(t==0)rows[Initial].add(pixel);
            if(t==1)rows[x<4?Edge:x>=32 && x<64?Static:x>=64 && x<68?Revealed:Moving].add(pixel);
            rows[t>=25?Stress:direct?Direct:Scaled].add(pixel);
        }
        rows[All].add(pixel);
    }
};
// The DX11 capture returns raw Z. Exercise the actual FP32 packing in
// Slang's translation on a stationary sample, independently of the traffic counters.
static void PairedDepth503()
{
    Texture<float4> src(Original),answer(Answer),out(Output);
    Texture<float2> flow(Flow);
    Texture<float> depth(Depth);
    Texture<uint2> history(Previous),next(Next);
    const uint2 size(width,height);
    src.data[0]=float4(0.f,.25f,.5f,1.f);
    answer.data[0]=float4(.5f,.75f,1.f,.625f);
    flow.data[0]=float2(0,0);
    ComputeThreadVaryingInput thread{};
    for(UINT mode=0;mode<5;++mode)
    {
        // Normal and reverse are the same physical jump. Mode 2 is the
        // rejected interpretation. Mode 3 stays put. Mode 4 has no history.
        const UINT inverted=mode!=0 && mode!=2;
        depth.data[0]=mode==0?.88f:mode<=2?.12f:.1f;
        const float oldZ=mode==2?.9f:.1f;
        history.data[0]=uint2((std::bit_cast<UINT>(oldZ)&~7u)|4u,0u);
        current::SLANG_ParameterGroup_Params_0 args{size,size,float2(1,1),float2(0,0),size,mode==4?2u:3u,inverted};
        current::GlobalParams_0 state{{&src},{&answer},{&flow},{&depth},{&history},{&out},{&next},&args};
        pixel={};
        current::ReduceGhost503_Thread(&thread,nullptr,&state);
        const auto packed=next.data[0].x;
        const UINT age=packed&7u;
        const float z=std::bit_cast<float>(packed&~7u);
        assert(age==((mode==2 || mode==3)?3u:0u) && !next.data[0].y);
        assert(std::abs(z-(mode==2?.88f:mode<2?.12f:.1f))<1e-6f);
        for(UINT c=0;c<3;++c)
            assert(out.data[0][c]==answer.data[0][c]-(age?.234375f:0.f));
        assert(out.data[0].w==answer.data[0].w);
        std::printf("DX11 raw mode=%u packed Z=%.8f age=%u RGB=%.6f alpha=%.6f\n",
                    mode,z,age,out.data[0].x,out.data[0].w);
    }
}

int main()
{
    PairedDepth503();
    Texture<float4> src(Original),nrTexture(Answer),outA(Output),outB(Output);
    Texture<float2> flow(Flow);
    Texture<float> depth(Depth);
    Texture<uint2> history(Previous);
    std::vector<HALF> rgb(width*height*4),nr(rgb.size()),mv(width*height*2);
    std::vector<float> z(width*height);
    Frame prev{};
    Counter a,b;
    for(UINT frame=0;frame<29;++frame)
    {
        if(frame==20 || frame==21)continue; // No #503 on missing guides.
        Frame f{};
#include "scene.inc"
        const UINT w=f.width,h=f.height,mw=f.motionWidth,mh=f.motionHeight;
        bool direct=w==mw && h==mh;
        bool valid=frame!=0 && frame!=22 && !f.reset && prev.width==w && prev.height==h &&
                   prev.depthInverted==f.depthInverted && prev.motionWidth==mw && prev.motionHeight==mh;
        if(!valid)history=Texture<uint2>(Previous,w,h);
        for(UINT i=0;i<width*height;++i)
        {
            for(int c=0;c<4;++c)
            {
                src.data[i][c]=f16tof32(rgb[4*i+c]);
                nrTexture.data[i][c]=f16tof32(nr[4*i+c]);
            }
            flow.data[i]=float2(f16tof32(mv[2*i]),f16tof32(mv[2*i+1]));
            depth.data[i]=z[i];
            // Four additional planes make the witness, midpoint and invalid previous occupant observable.
            if(frame>=25)
            {
                const UINT x=i%width;
                depth.data[i]=.2f;
                if(frame==25)flow.data[i].x=0;
                if(frame==27 && x==56)flow.data[i].x=-8;
                if(frame==27 && x==85)depth.data[i]=std::numeric_limits<float>::quiet_NaN();
            }
        }
        Texture<uint2> nextA(Next,w,h),nextB(Next,w,h);
        const float2 scale(f.motionScaleX*w/mw,f.motionScaleY*h/mh),jitter(prev.jitterX-f.jitterX,prev.jitterY-f.jitterY);
        prior::SLANG_ParameterGroup_Params_0 ka{uint2(w,h),uint2(mw,mh),scale,jitter,uint2(mw,mh),valid,f.depthInverted};
        current::SLANG_ParameterGroup_Params_0 kb{uint2(w,h),uint2(mw,mh),scale,jitter,uint2(mw,mh),
                                                 UINT(valid)+2*UINT(direct),f.depthInverted};
        prior::GlobalParams_0 pa{{&src},{&nrTexture},{&flow},{&depth},{&history},{&outA},{&nextA},&ka};
        current::GlobalParams_0 pb{{&src},{&nrTexture},{&flow},{&depth},{&history},{&outB},{&nextB},&kb};
        for(UINT y=0;y<height;++y)for(UINT x=0;x<width;++x)
        {
            const bool active=x<w && y<h;
            ComputeThreadVaryingInput thread{};
            thread.groupID=uint3(x/8,y/8,0);
            thread.groupThreadID=uint3(x%8,y%8,0);
            pixel={};
            prior::Before503_Thread(&thread,nullptr,&pa);
            a.append(frame,x,active,direct);
            Counts first=pixel;
            pixel={};
            current::ReduceGhost503_Thread(&thread,nullptr,&pb);
            b.append(frame,x,active,direct);
            // One additional uniform test per in-bounds guide. The old UV conversion is retained for scaled inputs.
            assert(first.uv==first.hits[Depth] && pixel.uv==(direct?0:first.uv));
            first.conditions[0]+=first.uv;
            first.taken[0]+=pixel.uv;
            first.uv=pixel.uv;
            assert(first==pixel);
            assert(!std::memcmp(&outA.at(x,y),&outB.at(x,y),sizeof(float4)));
            assert(outB.at(x,y).w==nrTexture.at(x,y).w);
            if(active)assert(!std::memcmp(&nextA.at(x,y),&nextB.at(x,y),sizeof(uint2)));
            else assert(!std::memcmp(&outB.at(x,y),&nrTexture.at(x,y),sizeof(float4)));
        }
        history.data.swap(nextB.data);
        prev=f;
    }
    constexpr const char* names[]{"static","moving","edge","revealed","initial","padding","direct","scaled","stress","all"};
    for(int i=0;i<Groups;++i)
    {
        std::printf("d0cff78 ");
        a.rows[i].print(names[i]);
        std::printf("current ");
        b.rows[i].print(names[i]);
    }
    assert(b.rows[Initial].exits[NoHistory]==131*47 && b.rows[Initial].hits[Previous]==0);
    assert(b.rows[Revealed].exits[Seed]==4*47 && b.rows[Revealed].hits[Original]==4*47);
    assert(b.rows[Static].hits[Original]==0 && b.rows[Moving].hits[Original]==0);
    assert(b.rows[Direct].uv==0 && b.rows[Scaled].uv>0 && b.rows[All].pixels==27*width*height);
    for(auto n:b.rows[All].ages)assert(n);
    for(auto n:b.rows[All].exits)assert(n);
    std::puts("PASS #503 old/current logical traffic, all age paths and exact raw values. No hardware timings.");
}
