#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>

// Linked into this experimental host only. No changes to the stage, runtime or SPIR-V.
namespace route42 {
inline void verify(bool ok) {
    if (!ok) throw std::runtime_error("Interleaved dispatch diverged from fixed 320x320 full path");
}
struct State {
    unsigned t{}, index{}, mask{};
    bool active{}, inNetwork{};
    void start(unsigned frame,const std::string& label) {
        verify(!active && frame<8 && label.size()==3 && label.find_first_not_of("01")==std::string::npos);
        t=frame; index=0; mask=unsigned((label[0]-'0')*4+(label[1]-'0')*2+label[2]-'0');
        active=true;
    }
    void finish() {
        verify(active && !inNetwork && index==5);
        active=false;
    }
    bool select(uint32_t* w) {
        // IP has 24 32-bit words. Recognize only the pinned Interleaved layout.
        if (w[0]!=320 || w[1]!=320 || w[4]!=320 || w[5]!=320 ||
            w[10]!=2 || w[16]!=320 || w[17]!=320) return false;
        std::printf("OBS t=%u i=%u mode=%u slot=%u flags=%08x\n",t,index,w[8],w[9],w[11]);
        const unsigned modes[2][5]={{5,0,1,0,1},{5,0,4,2,1}};
        verify(index<5 && w[8]==modes[t!=0][index] &&
               w[9]==(index==0 ? 0u : t==0 ? unsigned(index>=3) : t%2) &&
               w[2]==0 && w[3]==0 && w[14]==0 && w[15]==0 &&
               w[18]==0 && w[19]==0x3f800000u);
        const uint32_t before=w[11], mode=w[8];
        const uint32_t M=256u,C=512u,D=67108864u;
        verify(bool(before&131072u)==(t!=0 || mode==5) && (before&1024u)==0);
        const bool moved=t!=0 && mode!=5;
        const bool first=moved && mode==0, fill=moved && mode==4;
        verify(bool(before&4096u)==moved && bool(before&64u)==moved &&
               bool(before&1u)==(first||fill) && bool(before&2u)==first &&
               bool(before&0x80000000u)==(first || (moved&&mode==2)) &&
               bool(before&0x40000000u)==first && bool(before&0x20000000u)==first &&
               (before&(M|C))==((first||fill)?(M|C):0u) && bool(before&D)==fill);
        if (first && !(mask&4)) w[11]&=~M;
        if (first && !(mask&2)) w[11]&=~C;
        if (fill && !(mask&1)) w[11]&=~D;
        std::printf("ROUTE t=%u i=%u mask=%u mode=%u slot=%u before=%08x after=%08x\n",
                    t,index,mask,mode,w[9],before,w[11]);
        ++index;
        return true;
    }
};
inline thread_local State trace;
}

#ifndef SPLIT42_DRY
extern "C" VKAPI_ATTR void VKAPI_CALL __real_vkCmdPushConstants(
    VkCommandBuffer,VkPipelineLayout,VkShaderStageFlags,uint32_t,uint32_t,const void*);
extern "C" VKAPI_ATTR void VKAPI_CALL __wrap_vkCmdPushConstants(
    VkCommandBuffer cmd,VkPipelineLayout layout,VkShaderStageFlags stage,uint32_t offset,
    uint32_t bytes,const void* data) {
    auto& state=route42::trace;
    uint32_t words[24];
    if (state.active && !state.inNetwork && stage==VK_SHADER_STAGE_COMPUTE_BIT &&
        offset==0 && bytes==sizeof(words)) {
        std::memcpy(words,data,sizeof(words));
        if (state.select(words) && state.mask!=7) data=words;
    }
    __real_vkCmdPushConstants(cmd,layout,stage,offset,bytes,data);
}
#endif
