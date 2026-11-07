#ifndef LEMMY_NR_SOURCE_DETAIL_CORE_H
#define LEMMY_NR_SOURCE_DETAIL_CORE_H
// Original Lemmylevni source-guided NR composition. This exact scalar code is
// compiled into the production HLSL and the portable behavioral tests.
// No image history, semantic mask, model inference, exposure change or LUT.
#ifdef __cplusplus
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdint>
#define NRSD_INLINE inline
NRSD_INLINE float NrSourceDetailAbs(float x){return std::abs(x);}
NRSD_INLINE float NrSourceDetailPow(float x,float y){return std::pow(x,y);}
NRSD_INLINE float NrSourceDetailLog2(float x){return std::log2(x);}
NRSD_INLINE float NrSourceDetailExp2(float x){return std::exp2(x);}
NRSD_INLINE float NrSourceDetailSqrt(float x){return std::sqrt(x);}
NRSD_INLINE bool NrSourceDetailFinite(float x){return (std::bit_cast<std::uint32_t>(x)&0x7f800000u)!=0x7f800000u;}
#else
#define NRSD_INLINE
float NrSourceDetailAbs(float x){return abs(x);}
float NrSourceDetailPow(float x,float y){return pow(x,y);}
float NrSourceDetailLog2(float x){return log2(x);}
float NrSourceDetailExp2(float x){return exp2(x);}
float NrSourceDetailSqrt(float x){return sqrt(x);}
bool NrSourceDetailFinite(float x){return (asuint(x)&0x7f800000u)!=0x7f800000u;}
#endif
NRSD_INLINE float NrSourceDetailClamp(float x,float lo,float hi){return x<lo?lo:(x>hi?hi:x);}
NRSD_INLINE bool NrSourceDetailValidSdr(float x){return NrSourceDetailFinite(x)&&x>=0.f&&x<=1.f;}
NRSD_INLINE float NrSourceDetailToLinear(float x){return x<=.04045f?x/12.92f:NrSourceDetailPow((x+.055f)/1.055f,2.4f);}
NRSD_INLINE float NrSourceDetailToSrgb(float x){return x<=.0031308f?x*12.92f:1.055f*NrSourceDetailPow(x,1.f/2.4f)-.055f;}
NRSD_INLINE float NrSourceDetailLog(float y){return NrSourceDetailLog2(y>1.f/4096.f?y:1.f/4096.f);}
NRSD_INLINE float NrSourceDetailSmooth(float a,float b,float x){float t=NrSourceDetailClamp((x-a)/(b-a),0.f,1.f);return t*t*(3.f-2.f*t);}

// Same source-guided spatial support for both images. Comparing centered
// log-luminance makes a uniform multiplicative tone change independent of detail.
// The normalized difference energy gates the correction, so a coherent model
// edit is retained while erased/inverted source texture is anchored back.
NRSD_INLINE float NrSourceDetailStops(const float s[9],const float n[9],float strength)
{
    if(!NrSourceDetailFinite(strength)||strength<=0.f||strength>1.f)return 0.f;
    float weights[9];float sum=0.f,ms=0.f,mn=0.f;
    for(int i=0;i<9;++i){
        if(!NrSourceDetailFinite(s[i])||!NrSourceDetailFinite(n[i])||s[i]<-12.f||s[i]>0.f||n[i]<-12.f||n[i]>0.f)return 0.f;
        float d=s[i]-s[4];
        float spatial=float((i%3==1?2:1)*(i/3==1?2:1));
        weights[i]=spatial/(1.f+d*d);sum+=weights[i];ms+=weights[i]*s[i];mn+=weights[i]*n[i];
    }
    ms/=sum;mn/=sum;
    float vs=0.f,vn=0.f,cov=0.f;
    for(int j=0;j<9;++j){float a=s[j]-ms,b=n[j]-mn;vs+=weights[j]*a*a;vn+=weights[j]*b*b;cov+=weights[j]*a*b;}
    vs/=sum;vn/=sum;cov/=sum;
    const float mismatch=NrSourceDetailClamp((vs+vn-2.f*cov)/(vs+vn+1e-6f),0.f,1.f);
    const float sourceEvidence=NrSourceDetailSmooth(.03f,.12f,NrSourceDetailSqrt(vs));
    const float correction=strength*mismatch*sourceEvidence*((s[4]-ms)-(n[4]-mn));
    return NrSourceDetailClamp(correction,-.35f,.35f);
}
NRSD_INLINE float NrSourceDetailGain(float stops,float maxChannel)
{
    if(!NrSourceDetailFinite(stops)||!NrSourceDetailValidSdr(maxChannel)||maxChannel<=0.f)return 1.f;
    float gain=NrSourceDetailExp2(NrSourceDetailClamp(stops,-.35f,.35f));
    // A single shared gain preserves the model's linear RGB ratios. Gamut
    // limiting never clips channels independently or adds chroma/saturation.
    return gain*maxChannel>1.f?1.f/maxChannel:gain;
}
#undef NRSD_INLINE
#endif
