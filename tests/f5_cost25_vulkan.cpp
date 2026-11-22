// Dispatch unmodified Match on a partial group and compare FP16 flow XYZW and R8 age for every pixel.
#include "f5_vulkan_dispatch.h"

constexpr unsigned W=13, H=11, DW=27, DH=23;

void configure(Run& run,const char* shader) {
    run.image(W,H,VK_FORMAT_R32_SFLOAT,4); // current luma
    run.image(W,H,VK_FORMAT_R32_SFLOAT,4); // previous luma
    run.image((W+1)/2,(H+1)/2,VK_FORMAT_R16G16B16A16_SFLOAT,8);
    run.image(W,H,VK_FORMAT_R16G16B16A16_SFLOAT,8); // history
    run.image(DW,DH,VK_FORMAT_R32_SFLOAT,4);
    run.image(1,1,VK_FORMAT_R16G16B16A16_SFLOAT,8); // global motion
    run.image(1,1,VK_FORMAT_R32_UINT,4); // scene cut
    run.image(W,H,VK_FORMAT_R8_UINT,1); // previous age
    run.image(W,H,VK_FORMAT_R16G16B16A16_SFLOAT,8); // output flow
    run.image(W,H,VK_FORMAT_R8_UINT,1); // output age
    run.buffers.push_back(run.buffer(128,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT));
    run.setup(shader,"Match");
}

enum class Pattern { flat, edge, unique, invalid, cutoff, noDepth, cut, still };
void inputs(Run& run,Pattern test,bool reverse,bool look,bool inverse) {
    auto luma=[](int x,int y) { return float((x*37+y*43+x*y*17)%137)/137.f; };
    for (unsigned y=0; y<H; ++y) for (unsigned x=0; x<W; ++x) {
        static_cast<float*>(run.images[0].transfer.data)[y*W+x]=luma(x,y);
        static_cast<float*>(run.images[1].transfer.data)[y*W+x]=luma(test==Pattern::still?x:std::min(x+1,W-1),y);
    }
    std::memset(run.images[7].transfer.data,5,W*H);
    *static_cast<unsigned*>(run.images[6].transfer.data)=(test==Pattern::cut);
    for (unsigned y=0; y<DH; ++y) for (unsigned x=0; x<DW; ++x) {
        float d=.25f;
        if (test==Pattern::edge) d=x<DW/2?.7f:.25f;
        if (test==Pattern::unique) d=float(1+x+y*DW)/(1+DW*DH);
        if (test==Pattern::cutoff) d=x<DW/2 ? 0.f : .9999999f;
        if (test==Pattern::invalid) {
            const float values[]={NAN,INFINITY,-INFINITY,-.1f,1.25f,.5f};
            d=values[(x/4+y/5)%6];
        }
        static_cast<float*>(run.images[4].transfer.data)[y*DW+x]=d;
    }
    std::array<uint32_t,32> c{};
    auto f=[&](unsigned slot,float value){c[slot]=std::bit_cast<uint32_t>(value);};
    c[0]=W; c[1]=H; c[2]=(W+1)/2; c[3]=(H+1)/2; c[4]=2; c[5]=1;
    f(6,.03f); f(7,.5f); c[8]=1; f(9,.004f); c[10]=4; c[11]=test!=Pattern::noDepth;
    c[12]=DW; c[13]=DH; c[14]=reverse; c[15]=1; c[16]=inverse; c[17]=1;
    c[21]=8; c[22]=1; f(23,1.f/255.f); f(24,.015f); c[25]=look;
    f(26,.06f); f(27,8.f); f(28,1.e-6f); f(29,1.f/255.f);
    std::memcpy(run.buffers[0].data,c.data(),sizeof c);
}
int main(int argc,char** argv) { try {
    need(argc==3,"requires baseline and current Match SPIR-V");
    Run baseline, current;
    configure(baseline,argv[1]); configure(current,argv[2]);
    unsigned scenes=0, moving=0, supported=0;
    for (auto pattern : {Pattern::flat,Pattern::edge,Pattern::unique,Pattern::invalid,Pattern::cutoff,
                         Pattern::noDepth,Pattern::cut,Pattern::still})
        for (bool reversed : {false,true}) for (bool look : {false,true}) for (bool inverse : {false,true}) {
            for (auto* run : {&baseline,&current}) {
                inputs(*run,pattern,reversed,look,inverse);
                run->execute((W+7)/8,(H+7)/8);
            }
            for (unsigned slot : {8u,9u}) {
                auto& a=baseline.images[slot].transfer; auto& b=current.images[slot].transfer;
                if (std::memcmp(a.data,b.data,a.bytes)!=0) {
                    std::cerr<<"pattern="<<int(pattern)<<" reversed="<<reversed<<" look="<<look
                             <<" inverse="<<inverse<<" slot="<<slot<<"\n"; need(false,"C4 readback differs");
                }
            }
            auto* flow=static_cast<const uint16_t*>(current.images[8].transfer.data);
            auto* age=static_cast<const uint8_t*>(current.images[9].transfer.data);
            for (unsigned i=0;i<W*H;++i) {
                if (pattern==Pattern::cut) need(flow[4*i]==0 && flow[4*i+1]==0 && flow[4*i+2]==0 &&
                    flow[4*i+3]==0 && age[i]==0,"cut must clear flow and age");
                if (pattern==Pattern::still) need(age[i]==6,"still age must advance");
                if (pattern==Pattern::flat) {
                    float x=std::bit_cast<_Float16>(flow[4*i]), support=std::bit_cast<_Float16>(flow[4*i+3]);
                    need(std::isfinite(x) && std::isfinite(support) && support>=0 && support<=1,"invalid flat output");
                    if (std::abs(x)>.1f) ++moving;
                    if (support>0) ++supported;
                }
            }
            ++scenes;
        }
    need(moving && supported,"translated texture failed to exercise nonzero motion/support");
    std::cout<<"PASS scenes="<<scenes<<" pixels="<<scenes*W*H
             <<" nonzero_flat_x="<<moving<<" nonzero_flat_support="<<supported<<"\n";
    return 0;
} catch(const std::exception& e) { std::cerr<<"FAIL "<<e.what()<<'\n';return 1; } }
