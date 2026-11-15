#pragma once
#include "../backend/lmxxf_runtime/LmxxfNrApi.h"
#include "../backend/mochizuki_runtime/MochizukiNrControls.h"
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <string>
#include <cmath>
namespace Lemmylevni::NrCapture {
constexpr std::uint64_t MiB=1024ull*1024,MaxBytes=512*MiB;
constexpr unsigned MaxFrames=8;
// Capture v1 accepts these published x64 telemetry layouts. The
// complete pre-colour prefix (including model identity/settings) is required.
constexpr std::uint32_t PreviousInfoBytes=616,ColourInfoBytes=MOCHIZUKI_NR_INFO_COLOUR_BYTES,TimingInfoBytes=MOCHIZUKI_NR_INFO_TIMING_BYTES,CompletionInfoBytes=MOCHIZUKI_NR_INFO_COMPLETION_BYTES,CurrentInfoBytes=MOCHIZUKI_NR_INFO_INTERLEAVED_BYTES;
static_assert(offsetof(MochizukiNrInfo,prepared_colour_flags)==PreviousInfoBytes);
static_assert(offsetof(MochizukiNrInfo,timing_flags)==ColourInfoBytes);
static_assert(offsetof(MochizukiNrInfo,completion_flags)==TimingInfoBytes);
static_assert(offsetof(MochizukiNrInfo,interleaved_state)==CompletionInfoBytes);
static_assert(sizeof(MochizukiNrInfo)==CurrentInfoBytes);
constexpr bool SupportedInfoBytes(std::uint32_t bytes){return bytes==PreviousInfoBytes||bytes==ColourInfoBytes||bytes==TimingInfoBytes||bytes==CompletionInfoBytes||bytes==CurrentInfoBytes;}
#pragma pack(push,1)
struct TextureHeader {std::uint32_t width=0,height=0,format=0,rowBytes=0;std::uint64_t bytes=0;};
struct DiskHeader {
 char magic[8]{};std::uint32_t version=0,headerBytes=0,frameInfoBytes=0,controlsBytes=0,infoBytes=0,index=0,createFlags=0;
 float exposure=1;std::uint64_t capturedAt=0;std::uint32_t vendor=0,device=0,reserved[2]{};TextureHeader texture[4]{};
};
#pragma pack(pop)
static_assert(sizeof(DiskHeader)==160&&sizeof(TextureHeader)==24);
inline void Initialise(DiskHeader& h){std::memcpy(h.magic,"LMVNR136",8);h.version=1;h.headerBytes=sizeof(h);}
inline bool CaptureInfo(DiskHeader& header,MochizukiNrInfo& stored,const MochizukiNrInfo& observed){
 if(!SupportedInfoBytes(observed.struct_size))return false;
 stored={};std::memcpy(&stored,&observed,observed.struct_size);header.infoBytes=observed.struct_size;return true;
}
constexpr unsigned PixelBytes(unsigned format){
 switch(format){case 28:case 87:case 24:case 41:case 34:return 4;case 10:case 16:return 8;case 2:return 16;case 54:return 2;default:return 0;}
}
inline bool ValidTexture(const TextureHeader& t){
 if(!t.bytes)return !t.width&&!t.height&&!t.format&&!t.rowBytes;
 const auto pixel=PixelBytes(t.format);
 return pixel&&t.width&&t.height&&t.width<=16384&&t.height<=16384&&t.rowBytes==t.width*pixel&&
        t.bytes==std::uint64_t(t.rowBytes)*t.height&&t.bytes<=MaxBytes;
}
inline bool ValidHeader(const DiskHeader& h,unsigned index){
 if(std::memcmp(h.magic,"LMVNR136",8)||h.version!=1||h.headerBytes!=sizeof(h)||h.index!=index||index>=MaxFrames||
    h.frameInfoBytes!=sizeof(LmxxfNrFrameInfo)||h.controlsBytes!=sizeof(MochizukiNrControls)||!SupportedInfoBytes(h.infoBytes)||
    h.reserved[0]||h.reserved[1]||!std::isfinite(h.exposure)||h.exposure<=0||h.createFlags&~3u)return false;
 std::uint64_t total=0;for(const auto& t:h.texture){if(!ValidTexture(t)||t.bytes>MaxBytes-total)return false;total+=t.bytes;}
 return h.texture[0].bytes&&h.texture[3].bytes;
}
struct Budget {std::uint64_t used=0;bool Take(std::uint64_t n){if(!n||n>MaxBytes-used)return false;used+=n;return true;}};
inline bool Hash(const char* text){if(!text)return false;for(unsigned i=0;i<64;++i)if(!((text[i]>='0'&&text[i]<='9')||(text[i]>='a'&&text[i]<='f')))return false;return text[64]=='\0';}
inline bool Completed(std::uint64_t value,std::uint64_t target){return target&&value!=UINT64_MAX&&value>=target;}
struct Evidence {
 std::string hash;std::uint64_t generation=0;
 bool Observe(std::uint64_t expected,std::uint64_t actual,bool real,bool pinned,const char* model,std::uint64_t gen){
  if(!expected||expected!=actual||!real||!pinned||!Hash(model)||!gen)return false;
  if(!hash.empty()&&(hash!=model||generation!=gen))return false;
  hash=model;generation=gen;return true;
 }
};
inline bool CleanParameters(const LmxxfNrFrameInfo& f){return f.struct_size==sizeof(f)&&!f.session_id&&!f.list_generation&&!f.command_list&&!f.color&&!f.motion&&!f.depth&&
 f.color_width&&f.color_height&&f.color_width<=16384&&f.color_height<=16384&&!(f.flags&~65535u)&&f.passes<=30&&
 std::isfinite(f.model_scale)&&f.model_scale>=.25f&&f.model_scale<=1.f&&std::isfinite(f.transfer_strength)&&std::isfinite(f.color_strength);}
inline LmxxfNrFrameInfo Clean(LmxxfNrFrameInfo f){f.session_id=f.list_generation=0;f.command_list=f.color=f.motion=f.depth=nullptr;return f;}
}
