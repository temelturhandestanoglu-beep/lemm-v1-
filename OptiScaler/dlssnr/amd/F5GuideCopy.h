#pragma once
namespace AmdPresentExperimental {
inline constexpr const char* F5GuideCopyShader = R"(
Texture2D<float4> sourceMotion : register(t0);
Texture2D<float4> rawFlow : register(t1);
Texture2D<float> trustMask : register(t2);
RWTexture2D<float2> targetMotion : register(u0);
RWByteAddressBuffer statistics : register(u1);
cbuffer Size : register(b0) { uint width, height, flowWidth, flowHeight, measure; }
// Each byte counts at most 64 lanes, so adding the packed fields cannot carry
// into an adjacent counter. Keep this bound in sync with the thread-group size.
groupshared uint invalidStructureEvidence[64];
groupshared uint rejectedUnreliable[64];
groupshared uint invalidReasons[64];
[numthreads(8,8,1)] void main(uint3 p : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
    const bool inside=p.x<width && p.y<height;
    float2 v=float2(0,0);
    bool validMotion=true;
    if(inside){
        // F5's guide is already full-resolution, in pixels, current -> previous.
        // Keep the NR guide unchanged: confidence selects MFG admission, not a different vector field.
        v=sourceMotion.Load(int3(p.xy,0)).xy;
        validMotion=all(isfinite(v)) && all(abs(v)<=float2(width,height));
        targetMotion[p.xy]=validMotion ? v : float2(0,0);
    }
    // Uniform for the whole dispatch. Optional counter/readback allocation may fail while NR still works.
    if(measure==0)return;
    uint classifications=0, rejectionCounts=0, reasons=0;
    if(inside){
        uint fx=min(p.x*flowWidth/width,flowWidth-1);
        uint fy=min(p.y*flowHeight/height,flowHeight-1);
        float4 raw=rawFlow.Load(int3(fx,fy,0));
        float rejected=trustMask.Load(int3(fx,fy,0));
        bool validRaw=all(isfinite(raw.xy)) && all(abs(raw.xy)<=float2(width,height));
        bool validConfidence=isfinite(raw.z) && isfinite(raw.w) && raw.z>=0 && raw.z<=1 && raw.w>=0 && raw.w<=1;
        bool validMask=isfinite(rejected) && rejected>=0 && rejected<=1;
        bool valid=validMotion && validRaw && validConfidence && validMask;
        reasons=(validMotion ? 0u : 1u) | (validRaw ? 0u : 0x100u) |
            (validConfidence ? 0u : 0x10000u) | (validMask ? 0u : 0x1000000u);
        classifications=valid ? 0u : 1u;
        if(valid){
            // .z is structure; .w is vector support. Low structure alone is never a rejection.
            classifications=(raw.z<0.05 ? 0x100u : 0u) | (raw.w<0.2 ? 0x10000u : 0u);
            rejectionCounts=(rejected>=0.75 ? 1u : 0u) | (raw.w<0.2 && rejected>=0.75 ? 0x100u : 0u);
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
