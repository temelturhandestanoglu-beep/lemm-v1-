#pragma once
namespace AmdPresentExperimental {
inline constexpr const char* F5GuideCopyShader = R"(
Texture2D<float4> sourceMotion : register(t0);
Texture2D<float4> rawFlow : register(t1);
Texture2D<float> trustMask : register(t2);
RWTexture2D<float2> targetMotion : register(u0);
RWByteAddressBuffer statistics : register(u1);
cbuffer Size : register(b0) { uint width, height, flowWidth, flowHeight, measure, captureEnabled, modeFlags; }
// InputsVerified is set only by the matching current BuildGuides producer view.
Texture2D<float4> actualGuideInput : register(t3);
Texture2D<float> fullGuideDepth : register(t4);
Texture2D<float> proxyDepth : register(t5);
static const uint SurfaceApplied=1,UncoverApplied=2,HasDepth=4,ReversedInput=8,InputsVerified=16;
static const uint RepairSuccess=1,UnverifiedSource=2,InvalidDonor=4,InvalidDepth=8,InvalidCandidate=16,InvalidMappedEvidence=32;
bool MotionOK(float2 v) { return all(isfinite(v)) && all(abs(v)<=float2(width,height)); }
bool EvidenceOK(float4 v) { return MotionOK(v.xy) && isfinite(v.z) && isfinite(v.w) && v.z>=0 && v.z<=1 && v.w>=0 && v.w<=1; }
bool MaskOK(float v) { return isfinite(v) && v>=0 && v<=1; }
uint MotionReason(float2 v) {
    uint x=asuint(v.x)&0x7fffffffu,y=asuint(v.y)&0x7fffffffu;
    return (x>0x7f800000u?1u:0u)|(y>0x7f800000u?2u:0u)|
        (x==0x7f800000u?4u:0u)|(y==0x7f800000u?8u:0u)|
        (x<0x7f800000u&&abs(v.x)>width?16u:0u)|(y<0x7f800000u&&abs(v.y)>height?32u:0u);
}
// All donor inspection is confined to invalid-target threads. Capture uses one bounded packet.
bool Recover(uint2 p,float4 original,float4 mappedRaw,float mappedMask,out float2 candidate) {
    uint sw,sh,iw,ih,rw,rh,dw=0,dh=0,pw=0,ph=0,mw,mh;
    sourceMotion.GetDimensions(sw,sh);actualGuideInput.GetDimensions(iw,ih);rawFlow.GetDimensions(rw,rh);
    trustMask.GetDimensions(mw,mh);
    if(modeFlags&HasDepth){fullGuideDepth.GetDimensions(dw,dh);proxyDepth.GetDimensions(pw,ph);}
    uint flags=0;
    if(!(modeFlags&InputsVerified) || sw!=width || sh!=height || iw!=flowWidth || ih!=flowHeight ||
       rw!=flowWidth || rh!=flowHeight || mw!=flowWidth || mh!=flowHeight || !flowWidth || !flowHeight ||
       ((modeFlags&SurfaceApplied) && !(modeFlags&HasDepth)))flags|=UnverifiedSource;
    if(!EvidenceOK(mappedRaw)||!MaskOK(mappedMask))flags|=InvalidMappedEvidence;
    float rawDepth=0,here=0;
    if(modeFlags&HasDepth){
        if(dw!=width||dh!=height||pw!=flowWidth||ph!=flowHeight)flags|=InvalidDepth;
        else {
            rawDepth=fullGuideDepth.Load(int3(p,0));
            if(!isfinite(rawDepth)||rawDepth<0||rawDepth>1)flags|=InvalidDepth;
            else {here=min(1.0/max(rawDepth,1e-6),1e6);if(!isfinite(here)||here<=0||here>1e6)flags|=InvalidDepth;}
        }
    }
    float2 f=(float2(p)+0.5)/float2(width,height)*float2(flowWidth,flowHeight)-0.5;
    int2 f0=int2(floor(f));float2 t=f-float2(f0);
    int2 coords[4];float4 inputs[4],raws[4];float depths[4],bilinear[4],masks[4],apart[4];
    float closest=1e30;
    bool donorsReadable=iw==flowWidth&&ih==flowHeight&&rw==flowWidth&&rh==flowHeight&&mw==flowWidth&&mh==flowHeight&&flowWidth>0&&flowHeight>0;
    [unroll]for(int k=0;k<4;++k){
        int2 o=int2(k&1,k>>1);
        int2 q=clamp(f0+o,int2(0,0),int2(flowWidth,flowHeight)-1);coords[k]=q;
        bilinear[k]=(o.x!=0?t.x:1.0-t.x)*(o.y!=0?t.y:1.0-t.y);
        inputs[k]=float4(0,0,0,0);raws[k]=float4(0,0,0,0);depths[k]=0;masks[k]=0;apart[k]=0;
        if(donorsReadable){
            inputs[k]=actualGuideInput.Load(int3(q,0));raws[k]=rawFlow.Load(int3(q,0));masks[k]=trustMask.Load(int3(q,0));
            if(!EvidenceOK(inputs[k])||!EvidenceOK(raws[k])||!MaskOK(masks[k]))flags|=InvalidDonor;
        }
        if((modeFlags&HasDepth)&&pw==flowWidth&&ph==flowHeight){
            depths[k]=proxyDepth.Load(int3(q,0));
            if(!isfinite(depths[k])||depths[k]<1||depths[k]>1e6)flags|=InvalidDepth;
        }
        if(!isfinite(bilinear[k])||bilinear[k]<0||bilinear[k]>1)flags|=InvalidCandidate;
    }
    candidate=float2(0,0);
    if(flags==0){
        bool surface=(modeFlags&SurfaceApplied)!=0;
        bool flat=depths[0]>0&&depths[0]<1e30&&depths[0]==depths[1]&&depths[0]==depths[2]&&depths[0]==depths[3];
        if(surface&&!flat){
            [unroll]for(int j=0;j<4;++j){
                float rel=abs(depths[j]-here)/max(min(depths[j],here),1e-6);
                apart[j]=rel*rel;closest=min(closest,apart[j]);
                if(!isfinite(apart[j]))flags|=InvalidCandidate;
            }
        }
        float2 sum=float2(0,0);float total=0;
        [unroll]for(int n=0;n<4;++n){
            float w=surface?(bilinear[n]+1e-3)*(flat?1.0:exp(-(apart[n]-closest)/0.01)):bilinear[n];
            if(!isfinite(w)||w<0)flags|=InvalidCandidate;
            sum+=w*inputs[n].xy;total+=w;
        }
        if(!isfinite(total)||!(total>0)||!all(isfinite(sum)))flags|=InvalidCandidate;
        else {
            candidate=sum/total;
            float2 rounded=float2(f16tof32(f32tof16(candidate.x)),f16tof32(f32tof16(candidate.y)));
            if(!MotionOK(candidate)||!MotionOK(rounded))flags|=InvalidCandidate;
        }
    }
    bool success=flags==0;
    if(success)flags=RepairSuccess;
    if(measure!=0){uint previous;statistics.InterlockedAdd(success?40:44,1,previous);}
    if(measure!=0 && captureEnabled!=0){
        uint claimed;statistics.InterlockedCompareExchange(48,0,1,claimed);
        if(claimed==0){
            statistics.Store(52,1);statistics.Store(56,MotionReason(original.xy));statistics.Store(60,modeFlags);
            statistics.Store(64,p.x);statistics.Store(68,p.y);
            statistics.Store4(72,asuint(original));statistics.Store(88,asuint(rawDepth));statistics.Store(92,asuint(here));
            statistics.Store4(96,uint4(width,height,flowWidth,flowHeight));
            statistics.Store4(112,uint4(sw,sh,iw,ih));statistics.Store4(128,uint4(rw,rh,dw,dh));
            statistics.Store4(144,uint4(pw,ph,asuint(mappedMask),asuint(mappedRaw.x)));
            statistics.Store(160,asuint(mappedRaw.y));statistics.Store(164,asuint(candidate.x));statistics.Store(168,asuint(candidate.y));statistics.Store(172,flags);
            [unroll]for(int d=0;d<4;++d){uint base=176+d*52;
                statistics.Store(base,uint(coords[d].x));statistics.Store(base+4,uint(coords[d].y));
                statistics.Store4(base+8,asuint(inputs[d]));statistics.Store4(base+24,asuint(raws[d]));
                statistics.Store(base+40,asuint(depths[d]));statistics.Store(base+44,asuint(bilinear[d]));statistics.Store(base+48,asuint(masks[d]));
            }
            DeviceMemoryBarrier();statistics.Store(48,2);
        }
    }
    return success;
}

// Each byte counts at most 64 lanes, so adding the packed fields cannot carry
// into an adjacent counter. Keep this bound in sync with the thread-group size.
groupshared uint invalidStructureEvidence[64];
groupshared uint rejectedUnreliable[64];
groupshared uint invalidReasons[64];
[numthreads(8,8,1)] void main(uint3 p : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
    const bool inside=p.x<width && p.y<height;
    float2 v=float2(0,0);
    bool validMotion=true,repaired=false;
    float4 raw=float4(0,0,0,0);
    float rejected=0;
    bool validRaw=true,validConfidence=true,validMask=true;
    if(inside){
        float4 original=sourceMotion.Load(int3(p.xy,0));v=original.xy;
        validMotion=MotionOK(v);
        // Mapped evidence retains the original counter semantics. No donor reads on valid pixels.
        if(measure!=0 || !validMotion){
            uint fx=min(p.x*flowWidth/width,flowWidth-1);
            uint fy=min(p.y*flowHeight/height,flowHeight-1);
            raw=rawFlow.Load(int3(fx,fy,0));rejected=trustMask.Load(int3(fx,fy,0));
            validRaw=MotionOK(raw.xy);
            validConfidence=isfinite(raw.z)&&isfinite(raw.w)&&raw.z>=0&&raw.z<=1&&raw.w>=0&&raw.w<=1;
            validMask=MaskOK(rejected);
        }
        if(!validMotion){float2 candidate;repaired=Recover(p.xy,original,raw,rejected,candidate);if(repaired)v=candidate;}
        targetMotion[p.xy]=(validMotion||repaired)?v:float2(0,0);
    }
    if(measure==0)return;
    uint classifications=0,rejectionCounts=0,reasons=0;
    if(inside){
        bool valid=validMotion&&validRaw&&validConfidence&&validMask;
        reasons=(validMotion?0u:1u)|(validRaw?0u:0x100u)|(validConfidence?0u:0x10000u)|(validMask?0u:0x1000000u);
        classifications=valid?0u:1u;
        if(valid||repaired){
            classifications|=(raw.z<0.05?0x100u:0u)|(raw.w<0.2?0x10000u:0u);
            rejectionCounts=(rejected>=0.75?1u:0u)|(raw.w<0.2&&rejected>=0.75?0x100u:0u);
        }
    }
    invalidStructureEvidence[gi]=classifications;
    rejectedUnreliable[gi]=rejectionCounts;
    invalidReasons[gi]=reasons;
    GroupMemoryBarrierWithGroupSync();
    for(uint stride=32;stride>1;stride>>=1){
        if(gi<stride){
            invalidStructureEvidence[gi]+=invalidStructureEvidence[gi+stride];
            rejectedUnreliable[gi]+=rejectedUnreliable[gi+stride];
            invalidReasons[gi]+=invalidReasons[gi+stride];
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(gi==0){
        // Lane zero is at the top left of the group, including partial edge groups.
        const uint pixels=min(8u,width-p.x)*min(8u,height-p.y);
        const uint a=invalidStructureEvidence[0]+invalidStructureEvidence[1];
        const uint b=rejectedUnreliable[0]+rejectedUnreliable[1];
        const uint r=invalidReasons[0]+invalidReasons[1];
        const uint invalid=a&255u, lowStructure=(a>>8)&255u, weakEvidence=a>>16;
        const uint rejected=b&255u, unreliable=b>>8;
        uint previous;
        statistics.InterlockedAdd(0,pixels,previous);
        if(invalid) statistics.InterlockedAdd(4,invalid,previous);
        if(lowStructure) statistics.InterlockedAdd(8,lowStructure,previous);
        if(weakEvidence) statistics.InterlockedAdd(12,weakEvidence,previous);
        if(rejected) statistics.InterlockedAdd(16,rejected,previous);
        if(unreliable) statistics.InterlockedAdd(20,unreliable,previous);
        if(r&255u) statistics.InterlockedAdd(24,r&255u,previous);
        if((r>>8)&255u) statistics.InterlockedAdd(28,(r>>8)&255u,previous);
        if((r>>16)&255u) statistics.InterlockedAdd(32,(r>>16)&255u,previous);
        if(r>>24) statistics.InterlockedAdd(36,r>>24,previous);
    }
}
)";
}
