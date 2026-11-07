#pragma once
#include "LegacyFrameHistory.h"
namespace DlssNr::LegacyFrame {
// Per-swapchain evidence. Neither another swapchain nor a global display setting
// can supply missing provenance. Resize retains the explicit transfer, including HDR.
struct SwapchainColor {
 SourceStamp source{};
 unsigned width=0,height=0;Format format=Format::Unsupported;bool knownSrgb=false;
 void Created(unsigned w,unsigned h,Format f,std::uint64_t identity=0){Resized(w,h,f);source={identity,1};knownSrgb=f!=Format::Unsupported;}
 void Resized(unsigned w,unsigned h,Format f){width=w;height=h;format=f;++source.generation;}
 void Set(bool srgb){if(knownSrgb!=srgb)++source.generation;knownSrgb=srgb;}
 bool Matches(unsigned w,unsigned h,Format f)const{return knownSrgb&&w&&h&&w==width&&h==height&&f==format&&f!=Format::Unsupported;}
};
}
