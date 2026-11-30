#ifndef NR_COLOUR_GUARD_PALETTE_H
#define NR_COLOUR_GUARD_PALETTE_H
#include "NrColourGuardCore.h"
#ifdef __cplusplus
#define NCP_INLINE inline
#else
#define NCP_INLINE
#endif
#define NCG_BINS 25
// Means are normalized by eligible count; variance is Var(log R/G residual)
// + Var(log B/G residual). Source centroids guard against material substitution
// inside a colour cell. No screen-area weight enters the final location estimate.
struct NcgBin {float count,x,y,variance,sx,sy,luma,sourceVariance;};
struct NcgEstimate {float x,y,confidence,rawExtent;};
NCP_INLINE int NcgAxis(float x){return x< -1.f?0:x< -.25f?1:x<.25f?2:x<1.f?3:4;}
NCP_INLINE int NcgIndex(float x,float y){return NcgAxis(x)+5*NcgAxis(y);}
NCP_INLINE float NcgBinWeight(NcgBin b,float pixels){
    return NcgSmooth(8.f,32.f,b.count)*NcgSmooth(.0001f,.0005f,b.count/pixels)*
        (1.f-NcgSmooth(.02f,.16f,b.variance));
}
NCP_INLINE bool NcgReferenceValid(const NcgBin bins[NCG_BINS],float pixels){
    float support=0.f,coverage=0.f;
    for(int i=0;i<NCG_BINS;++i){float w=NcgBinWeight(bins[i],pixels);support+=w;coverage+=bins[i].count*w;}
    return support>=2.95f&&coverage/pixels>=.02f;
}
NCP_INLINE float NcgMedian(float values[NCG_BINS],int count){
    for(int i=1;i<count;++i){float v=values[i];int j=i-1;
        while(j>=0&&values[j]>v){values[j+1]=values[j];--j;}values[j+1]=v;}
    return count?values[(count-1)/2]:0.f;
}
NCP_INLINE NcgEstimate NcgCompare(const NcgBin reference[NCG_BINS],const NcgBin current[NCG_BINS],float pixels,float limit){
    NcgEstimate result={0.f,0.f,0.f,0.f};
    if(!NcgFinite(limit)||limit<.25f||limit>2.f)return result;
    float w[NCG_BINS],dx[NCG_BINS],dy[NCG_BINS],dl[NCG_BINS];
    float tx[NCG_BINS],ty[NCG_BINS],tl[NCG_BINS];int count=0;
    for(int i=0;i<NCG_BINS;++i){
        NcgBin a=reference[i],b=current[i];
        float chromaDistance=NcgMax(NcgAbs(a.sx-b.sx),NcgAbs(a.sy-b.sy));
        w[i]=NcgMin(NcgBinWeight(a,pixels),NcgBinWeight(b,pixels))*(1.f-NcgSmooth(.08f,.35f,chromaDistance))*
            (1.f-NcgSmooth(.01f,.06f,NcgAbs(a.sourceVariance-b.sourceVariance)));
        dx[i]=b.x-a.x;dy[i]=b.y-a.y;dl[i]=b.luma-a.luma;
        if(w[i]>.05f){tx[count]=dx[i];ty[count]=dy[i];tl[count]=dl[i];++count;}
    }
    if(count<3)return result;
    float mx=NcgMedian(tx,count),my=NcgMedian(ty,count),ml=NcgMedian(tl,count);
    float support=0.f,total=0.f,coverage=0.f,x=0.f,y=0.f;
    for(int j=0;j<NCG_BINS;++j){
        total+=w[j];
        // A real exposure change may move every source bin together. Local
        // illumination/material substitution must agree with that common move.
        float v=w[j]*(1.f-NcgSmooth(.5f,1.f,NcgAbs(dl[j]-ml)))*
            (1.f-NcgSmooth(.08f,.35f,NcgMax(NcgAbs(dx[j]-mx),NcgAbs(dy[j]-my))));
        support+=v;coverage+=NcgMin(reference[j].count,current[j].count)*v;
        x+=dx[j]*v;y+=dy[j]*v;
    }
    if(support<=0.f||total<=0.f)return result;
    float confidence=NcgSmooth(2.f,3.f,support)*NcgSmooth(.005f,.02f,coverage/pixels)*
        NcgSmooth(.5f,.8f,support/total)*(1.f-NcgSmooth(1.5f,3.f,NcgAbs(ml)));
    x/=support;y/=support;
    float extent=NcgMax(0.f,NcgMax(x,y))-NcgMin(0.f,NcgMin(x,y));
    float bounded=extent>limit?limit/extent:1.f;
    result.rawExtent=extent;
    result.x=x*bounded*confidence;result.y=y*bounded*confidence;result.confidence=confidence;
    return result;
}
// Apply only the common cast; preserve the full hue-dependent reference grade,
// model luminance, fine luminance detail, and alpha. No source image mixing.
NCP_INLINE NcgColour NcgCorrect(NcgColour model,NcgEstimate shift){
    if(!NcgValidColour(model)||!NcgFinite(shift.x)||!NcgFinite(shift.y)||
        NcgAbs(shift.x)+NcgAbs(shift.y)<1e-7f||shift.confidence<=0.f)return model;
    NcgColour n=model;n.r=NcgDecode(n.r);n.g=NcgDecode(n.g);n.b=NcgDecode(n.b);
    float ny=NcgLuma(n);if(ny<=1e-7f)return model;
    NcgColour q=n;q.r*=NcgExp(-shift.x);q.b*=NcgExp(-shift.y);
    float gain=ny/NcgLuma(q);q.r*=gain;q.g*=gain;q.b*=gain;
    float mix=NcgMin(NcgGamut(n.r,q.r),NcgMin(NcgGamut(n.g,q.g),NcgGamut(n.b,q.b)));
    q.r=NcgEncode(n.r+(q.r-n.r)*mix);q.g=NcgEncode(n.g+(q.g-n.g)*mix);q.b=NcgEncode(n.b+(q.b-n.b)*mix);q.a=model.a;
    return q;
}
// 1.1.4 C4: keep the corrected NR luminance, move chromaticity toward the game's source.
NCP_INLINE NcgColour NcgChromaFidelity(NcgColour corrected,NcgColour source,float fidelity){
    if(!(fidelity>0.f)||!NcgValidColour(corrected)||!NcgValidColour(source))return corrected;
    fidelity=NcgMin(fidelity,1.f);
    NcgColour n=corrected;n.r=NcgDecode(n.r);n.g=NcgDecode(n.g);n.b=NcgDecode(n.b);
    NcgColour s=source;s.r=NcgDecode(s.r);s.g=NcgDecode(s.g);s.b=NcgDecode(s.b);
    float ny=NcgLuma(n),sy=NcgLuma(s);if(ny<=1e-7f||sy<=1e-7f)return corrected;
    float k=ny/sy;NcgColour q=s;q.r*=k;q.g*=k;q.b*=k;           // source hue/saturation at NR luminance
    float mix=fidelity*NcgMin(NcgGamut(n.r,q.r),NcgMin(NcgGamut(n.g,q.g),NcgGamut(n.b,q.b)));
    NcgColour o=corrected;
    o.r=NcgEncode(n.r+(q.r-n.r)*mix);o.g=NcgEncode(n.g+(q.g-n.g)*mix);o.b=NcgEncode(n.b+(q.b-n.b)*mix);
    return o;
}
#undef NCP_INLINE
#endif
