#ifndef LMV_NR_LOCAL_CONFIDENCE
#define LMV_NR_LOCAL_CONFIDENCE
// Independent implementation of raw-source local history confidence, inspired by
// 3zwr1/AMD-NR---OptiScaler TemporalStability.h (GPL-3.0). No model arithmetic changes.
#ifdef __cplusplus
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>
namespace Lemmylevni::NrLocal {
inline bool NrFinite(float x){return (std::bit_cast<std::uint32_t>(x)&0x7f800000u)!=0x7f800000u;}
inline float NrMax(float a,float b){return std::max(a,b);}
inline float NrMin(float a,float b){return std::min(a,b);}
inline float NrAbs(float x){return std::abs(x);}
#else
bool NrFinite(float x){return (asuint(x)&0x7f800000u)!=0x7f800000u;}
#define NrMax max
#define NrMin min
#define NrAbs abs
#endif
// Nine spatially spread, motion-reprojected raw luma samples. Eight must
// agree; abrupt flashes, clipping and dark quantisation are not exposure.
float NrExposureRatio(float now,float before) {
 if(!NrFinite(now)||!NrFinite(before)||now<.03||before<.03||now>.85||before>.85)return 0.0;
 return now/before;
}
float NrExposureGain(float ratios[9]) {
 float sorted[9];
 for(int k=0;k<9;++k)sorted[k]=NrFinite(ratios[k])&&ratios[k]>0?ratios[k]:0.0;
 for(int i=1;i<9;++i)for(int j=i;j>0;--j){
  float a=sorted[j-1],b=sorted[j];sorted[j-1]=NrMin(a,b);sorted[j]=NrMax(a,b);
 }
 float median=sorted[4];
 if(median<.8||median>1.25)return 1.0;
 int agree=0;for(int n=0;n<9;++n)if(NrAbs(sorted[n]/median-1.0)<=.025)++agree;
 return agree>=8?median:1.0;
}
float NrLocalRejection(float currentMean,float previousMean,float sigma,float tolerance) {
 if(!NrFinite(currentMean)||!NrFinite(previousMean)||!NrFinite(sigma)||!NrFinite(tolerance)||
    currentMean<0||previousMean<0||sigma<0||tolerance<0)return 1.0;
 float allowed=NrMax(tolerance,.04)*NrMax(NrMax(currentMean,previousMean),.05)+2.0/255.0+NrMin(sigma*.25,.03);
 float x=NrMin(1.0,NrMax(0.0,(NrAbs(currentMean-previousMean)-allowed)/allowed));
 return x*x*(3.0-2.0*x);
}
float NrMaskMemory(float previous,float decay) {
 if(!NrFinite(previous)||!NrFinite(decay)||previous<0||previous>1||decay<0||decay>1)return 1.0;
 return previous*decay;
}
#ifdef __cplusplus
}
#endif
#endif
