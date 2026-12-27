// Exercise the exact push-constant adapter with a CPU sink, without any Vulkan headers or runtime.
#include <array>
#include <cstdint>
#include <cstring>
#include <cassert>
using VkCommandBuffer=uint32_t;
using VkPipelineLayout=uint32_t;
using VkShaderStageFlags=uint32_t;
constexpr uint32_t VK_SHADER_STAGE_COMPUTE_BIT=32;
#define VKAPI_ATTR
#define VKAPI_CALL
#include "route.hpp"

using Push=std::array<uint32_t,24>;
static Push captured;
static const void* alias;
extern "C" void __real_vkCmdPushConstants(uint32_t,uint32_t,uint32_t,uint32_t,uint32_t bytes,const void* data){
    assert(bytes==96);
    std::memcpy(captured.data(),data,96);
    alias=data;
}
void send(const Push& p) { __wrap_vkCmdPushConstants(0,1,32,0,96,p.data()); }
int main(){
    auto& live=route42::trace;
    for(int mask=7;mask>=0;--mask){
        std::string label;
        for(int k:{4,2,1}) label+=(mask&k?'1':'0');
        for(unsigned t=0;t<8;t++){
            live.start(t,label);
            Push w{};
            send(w);
            assert(live.index==0 && captured==w && alias==w.data());
            for(unsigned i=0;i<5;i++){
                const int mode=(t?"50421":"50101")[i]-'0';
                const bool moved=t && i>0;
                uint32_t flags=((t || mode==5) ? 131072u : 0u)|268435456u;
                if (moved) flags|=4096|64|8192;
                if (moved && mode==0) flags|=0xe0000000u|3|256|512;
                if (moved && mode==4) flags|=1|256|512|67108864;
                if (moved && mode==2) flags|=0x80000000u;
                w[0]=w[1]=w[4]=w[5]=w[16]=w[17]=320;
                w[8]=mode; w[9]=t?(i?t%2:0):i>=3; w[10]=2; w[11]=flags;
                w[19]=0x3f800000u;
                live.inNetwork=true;
                send(w);
                assert(live.index==i && captured==w && alias==w.data());
                live.inNetwork=false;
                Push expected=w;
                if (moved && mode==0) expected[11]-=256*!(mask&4)+512*!(mask&2);
                if (moved && mode==4) expected[11]-=67108864*!(mask&1);
                send(w);
                assert(live.index==i+1 && w[11]==flags && captured==expected);
                if(mask==7) assert(alias==w.data());
            }
            live.finish();
        }
    }
    bool rejected=false;
    try { live.start(0,"02x"); } catch(const std::runtime_error&) { rejected=true; }
    assert(rejected);
    rejected=false;
    live.start(0,"100");
    try { live.finish(); } catch(const std::runtime_error&) { rejected=true; }
    assert(rejected);
}
