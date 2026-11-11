#pragma once
#include "NrCaptureFormat.h"
#include <istream>
namespace Lemmylevni::NrCapture {
inline bool ValidReplayInfo(const MochizukiNrInfo& info){return SupportedInfoBytes(info.struct_size);}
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
