#pragma once
#include "LegacyFrameHistory.h"
namespace DlssNr::LegacyFrame {
// Per-swapchain evidence. Neither another swapchain nor a global display setting
// can supply missing provenance. Resize retains the explicit transfer, including HDR.
struct SwapchainColor {
 SourceStamp source{};
 unsigned width=0,height=0;Format format=Format::Unsupported;bool knownSrgb=false;
 void Created(unsigned w,unsigned h,Format f,std::uint64_t identity=0){Resized(w,h,f);source={identity,1};knownSrgb=f==Format::Rgba8||f==Format::Bgra8;source.transfer=knownSrgb?Transfer::CompatibleSdr:Transfer::Unknown;}
 void Resized(unsigned w,unsigned h,Format f){width=w;height=h;format=f;++source.generation;
  if(source.transfer==Transfer::Unknown||source.transfer==Transfer::CompatibleSdr){knownSrgb=f==Format::Rgba8||f==Format::Bgra8;source.transfer=knownSrgb?Transfer::CompatibleSdr:Transfer::Unknown;}
 }
 void Set(bool srgb){auto transfer=srgb?Transfer::Sdr:Transfer::NonSdr;if(source.transfer!=transfer)++source.generation;knownSrgb=srgb;source.transfer=transfer;}
 bool Matches(unsigned w,unsigned h,Format f)const{return knownSrgb&&w&&h&&w==width&&h==height&&f==format&&f!=Format::Unsupported;}
};
// An explicit decision belongs to this source and overrides compatible format defaults.
inline bool SourceSdr(SourceStamp source,bool knownSdr,bool compatible8){
 if(source.transfer==Transfer::NonSdr)return false;
 if(source.transfer==Transfer::Sdr)return true;
 return knownSdr || (compatible8 && (source.transfer==Transfer::Unknown||source.transfer==Transfer::CompatibleSdr));
}

// Present already checked the frame format. A copied RGBA8 resource cannot
// establish the original Vulkan/WGL transfer. DXGI tracks its own default.
inline bool DanielPresentSdr(Transport transport, SourceStamp source, bool knownSdr)
{
    if (source.transfer == Transfer::NonSdr) return false;
    if (knownSdr) return true;
    const bool dxgi = transport == Transport::Dx11 || transport == Transport::Dx12;
    return dxgi && (source.transfer == Transfer::Sdr || source.transfer == Transfer::CompatibleSdr);
}
}
