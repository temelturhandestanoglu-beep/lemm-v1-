#pragma once
#include "NrCaptureFormat.h"
#include <istream>
namespace Lemmylevni::NrCapture {
inline bool ValidReplayInfo(const MochizukiNrInfo& info){return SupportedInfoBytes(info.struct_size);}
// Only the explicit Interleaved A/B tool mode may change observed work. Model,
// input, settings and output identity checks remain independent and mandatory.
constexpr bool ReplayPassesMatch(unsigned captured,unsigned actual,bool interleaved){
 return captured>0&&actual>0&&(interleaved?actual<=8:captured==actual);
}
// Fingerprints describe requested Fast preferences, independent of actual model work.
inline const char* ReplayFastSettings(const MochizukiNrInfo& captured,const MochizukiNrInfo& replayed){
 if(!ValidReplayInfo(captured)||!ValidReplayInfo(replayed)||!captured.fast_settings_key||!replayed.fast_settings_key)
  return "bilinmiyor";
 return captured.fast_settings_key==replayed.fast_settings_key?"eşleşiyor":"farklı";
}
inline bool ReadInfoBlock(std::istream& in,std::uint32_t declared,MochizukiNrInfo& info){
 info={};
 if(!SupportedInfoBytes(declared))return false;
 in.read(reinterpret_cast<char*>(&info),declared);
 return bool(in)&&info.struct_size==declared;
}
inline std::uint64_t FrameBytes(const DiskHeader& h){
 std::uint64_t bytes=sizeof(DiskHeader)+h.frameInfoBytes+h.controlsBytes+h.infoBytes;
 for(const auto& t:h.texture)bytes+=t.bytes;
 return bytes;
}
}
