#pragma once
#include "LegacyFrameColor.h"
#include <dxgi1_4.h>
#include <atomic>
namespace DlssNr::LegacyFrame {
inline std::atomic<std::uint64_t> nextSourceIdentity{0};
inline constexpr GUID ColorKey={0x7f56e3ad,0x776e,0x443d,{0xb5,0xdc,0x32,0x08,0xcb,0xad,0xf0,0x24}};
inline Format ColorFormat(DXGI_FORMAT f){return f==DXGI_FORMAT_R8G8B8A8_UNORM?Format::Rgba8:f==DXGI_FORMAT_B8G8R8A8_UNORM?Format::Bgra8:f==DXGI_FORMAT_R10G10B10A2_UNORM?Format::Rgb10:Format::Unsupported;}
inline bool ReadColor(IDXGISwapChain* sc,SwapchainColor& c){UINT size=sizeof(c);return sc&&SUCCEEDED(sc->GetPrivateData(ColorKey,&size,&c))&&size==sizeof(c);}
inline void CreatedColor(IDXGISwapChain* sc){
 SwapchainColor c;if(ReadColor(sc,c))return;DXGI_SWAP_CHAIN_DESC desc{};
 if(!sc||FAILED(sc->GetDesc(&desc)))return;
 // Microsoft: standard integer 8-bit RGBA in non-Advanced-Color apps is sRGB.
 // Explicit SetColorSpace1 below overrides it, including unknown/HDR transfers.
 // https://learn.microsoft.com/en-us/windows/win32/wcs/advanced-color-icc-profiles
 c.Created(desc.BufferDesc.Width,desc.BufferDesc.Height,ColorFormat(desc.BufferDesc.Format),++nextSourceIdentity);
 sc->SetPrivateData(ColorKey,sizeof(c),&c);
}
inline void ResizeColor(IDXGISwapChain* sc){SwapchainColor c;DXGI_SWAP_CHAIN_DESC desc{};
 if(!ReadColor(sc,c))return;
 if(SUCCEEDED(sc->GetDesc(&desc)))c.Resized(desc.BufferDesc.Width,desc.BufferDesc.Height,ColorFormat(desc.BufferDesc.Format));else c={};
 sc->SetPrivateData(ColorKey,sizeof(c),&c);
}
inline void ChangedColor(IDXGISwapChain* sc,DXGI_COLOR_SPACE_TYPE color){SwapchainColor c;if(!ReadColor(sc,c))return;
 // DXGI G22/P709 explicitly means the piecewise sRGB curve, not a 2.2 power.
 // https://learn.microsoft.com/en-us/windows/win32/api/dxgicommon/ne-dxgicommon-dxgi_color_space_type
 c.Set(color==DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709);sc->SetPrivateData(ColorKey,sizeof(c),&c);
}
inline SourceStamp SwapchainSource(IDXGISwapChain* sc){SwapchainColor c;return ReadColor(sc,c)?c.source:SourceStamp{};}
inline bool SwapchainSrgb(IDXGISwapChain* sc){SwapchainColor c;DXGI_SWAP_CHAIN_DESC d{};
 return ReadColor(sc,c)&&SUCCEEDED(sc->GetDesc(&d))&&c.Matches(d.BufferDesc.Width,d.BufferDesc.Height,ColorFormat(d.BufferDesc.Format));
}
}
