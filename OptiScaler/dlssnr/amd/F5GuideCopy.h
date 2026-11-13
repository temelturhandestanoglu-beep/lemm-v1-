#pragma once
namespace AmdPresentExperimental {
inline constexpr const char* F5GuideCopyShader = R"(
Texture2D<float4> sourceMotion : register(t0);
Texture2D<float4> rawFlow : register(t1);
Texture2D<float> trustMask : register(t2);
RWTexture2D<float2> targetMotion : register(u0);
RWByteAddressBuffer statistics : register(u1);
cbuffer Size : register(b0) { uint width, height, flowWidth, flowHeight, measure; }
groupshared uint groupPixels[64];
groupshared uint groupInvalid[64];
groupshared uint groupStructure[64];
groupshared uint groupEvidence[64];
groupshared uint groupRejected[64];
groupshared uint groupUnreliable[64];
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
    groupPixels[gi]=inside ? 1u : 0u;
    groupInvalid[gi]=groupStructure[gi]=groupEvidence[gi]=groupRejected[gi]=groupUnreliable[gi]=0;
    if(inside){
        uint fx=min(p.x*flowWidth/width,flowWidth-1);
        uint fy=min(p.y*flowHeight/height,flowHeight-1);
        float4 raw=rawFlow.Load(int3(fx,fy,0));
        float rejected=trustMask.Load(int3(fx,fy,0));
        bool valid=validMotion && all(isfinite(raw)) && all(abs(raw.xy)<=float2(width,height)) &&
            isfinite(rejected) && raw.z>=0 && raw.z<=1 && raw.w>=0 && raw.w<=1 && rejected>=0 && rejected<=1;
        groupInvalid[gi]=valid ? 0u : 1u;
        if(valid){
            // .z is structure; .w is vector support. Low structure alone is never a rejection.
            groupStructure[gi]=raw.z<0.05 ? 1u : 0u;
            groupEvidence[gi]=raw.w<0.2 ? 1u : 0u;
            groupRejected[gi]=rejected>=0.75 ? 1u : 0u;
            groupUnreliable[gi]=(raw.w<0.2 && rejected>=0.75) ? 1u : 0u;
        }
    }
    // All lanes, including image padding, must reach every group barrier.
    GroupMemoryBarrierWithGroupSync();
    for(uint stride=32;stride>0;stride>>=1){
        if(gi<stride){
            groupPixels[gi]+=groupPixels[gi+stride];groupInvalid[gi]+=groupInvalid[gi+stride];
            groupStructure[gi]+=groupStructure[gi+stride];groupEvidence[gi]+=groupEvidence[gi+stride];
            groupRejected[gi]+=groupRejected[gi+stride];groupUnreliable[gi]+=groupUnreliable[gi+stride];
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(gi==0){
        uint previous;
        statistics.InterlockedAdd(0,groupPixels[0],previous);statistics.InterlockedAdd(4,groupInvalid[0],previous);
        statistics.InterlockedAdd(8,groupStructure[0],previous);statistics.InterlockedAdd(12,groupEvidence[0],previous);
        statistics.InterlockedAdd(16,groupRejected[0],previous);statistics.InterlockedAdd(20,groupUnreliable[0],previous);
    }
}
)";
}
