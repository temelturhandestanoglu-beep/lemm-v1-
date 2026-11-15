#ifndef NR_COLOUR_GUARD_CORE_H
#define NR_COLOUR_GUARD_CORE_H
// Shared exact SDR transfer functions and scalar helpers for the anchored
// source-conditioned palette estimator. No previous image is sampled.
#ifdef __cplusplus
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>
#define NCG_INLINE inline
NCG_INLINE bool NcgFinite(float x){return (std::bit_cast<std::uint32_t>(x)&0x7f800000u)!=0x7f800000u;}
NCG_INLINE float NcgPow(float x,float y){return std::pow(x,y);}
NCG_INLINE float NcgLog(float x){return std::log2(x);}
NCG_INLINE float NcgExp(float x){return std::exp2(x);}
#else
#define NCG_INLINE
bool NcgFinite(float x){return (asuint(x)&0x7f800000u)!=0x7f800000u;}
float NcgPow(float x,float y){return pow(x,y);}
float NcgLog(float x){return log2(x);}
float NcgExp(float x){return exp2(x);}
#endif
struct NcgColour {float r,g,b,a;};
NCG_INLINE float NcgMin(float a,float b){return a<b?a:b;}
NCG_INLINE float NcgMax(float a,float b){return a>b?a:b;}
NCG_INLINE float NcgAbs(float a){return a<0?-a:a;}
NCG_INLINE float NcgSmooth(float a,float b,float x){float t=NcgMax(0.f,NcgMin(1.f,(x-a)/(b-a)));return t*t*(3.f-2.f*t);}
NCG_INLINE bool NcgValid(float x){return NcgFinite(x)&&x>=0.f&&x<=1.f;}
NCG_INLINE bool NcgValidColour(NcgColour x){return NcgValid(x.r)&&NcgValid(x.g)&&NcgValid(x.b);}
NCG_INLINE float NcgDecode(float x){return x<=.04045f?x/12.92f:NcgPow((x+.055f)/1.055f,2.4f);}
NCG_INLINE float NcgEncode(float x){return x<=.0031308f?x*12.92f:1.055f*NcgPow(x,1.f/2.4f)-.055f;}
NCG_INLINE float NcgLuma(NcgColour x){return .2126f*x.r+.7152f*x.g+.0722f*x.b;}
NCG_INLINE float NcgGamut(float oldValue,float newValue){return newValue>1.f?(1.f-oldValue)/(newValue-oldValue):1.f;}
#undef NCG_INLINE
#endif
