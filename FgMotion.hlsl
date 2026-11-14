
Texture2D<float4> sourceMotion : register(t0);
Texture2D<float4> rawFlow : register(t1);
Texture2D<float> trustMask : register(t2);
RWTexture2D<float2> targetMotion : register(u0);
RWTexture2D<float2> fgMotion : register(u2);
RWByteAddressBuffer statistics : register(u1);
cbuffer Size : register(b0) { uint width, height, flowWidth, flowHeight, measure, haveDepthPair, writeFg; }
Texture2D<float> depthNow : register(t3);     // proxy depth, larger is farther
Texture2D<float> depthBefore : register(t4);
Texture2D<float> lumaNow : register(t5);
Texture2D<float> lumaBefore : register(t6);
Texture2D<float> nearDepth : register(t7);    // full-size reversed-Z guide
groupshared float4 cellRepair[16];
groupshared float4 cellFlow[16];
groupshared float cellMask[16];

bool sameSurface(float a, float b) {
    return a > 0 && b > 0 && isfinite(a) && isfinite(b) &&
           abs(a-b) <= 0.025 * min(a,b);
}

bool trustedPair(int2 c, int2 axis, float z, out float2 v) {
    v=0;
    int2 a=c-axis, b=c+axis;
    if(any(a<0) || any(b>=int2(flowWidth,flowHeight))) return false;
    float4 va=rawFlow.Load(int3(a,0)), vb=rawFlow.Load(int3(b,0));
    if(!all(isfinite(va)) || !all(isfinite(vb)) ||
       va.w<0.6 || vb.w<0.6 || va.w>1 || vb.w>1 ||
       any(abs(va.xy)>float2(width,height)) || any(abs(vb.xy)>float2(width,height)) ||
       any(abs(va.xy-vb.xy)>0.75)) return false;
    if(!(trustMask.Load(int3(a,0))<=0.25 && trustMask.Load(int3(b,0))<=0.25)) return false;
    if(!sameSurface(z,depthNow.Load(int3(a,0))) || !sameSurface(z,depthNow.Load(int3(b,0)))) return false;
    v=(va.xy+vb.xy)*0.5;
    return true;
}

// A low-evidence vector can be revalidated only where the same local depth and
// luma pattern is still visible. With no independent neighbour support the
// patch must resolve translation in two directions.
bool matchesHistory(int2 c, float2 v, float z, bool needCorner) {
    float2 q=float2(c)+v*float2(flowWidth,flowHeight)/float2(width,height);
    int2 prev=int2(floor(q+0.5)), limit=int2(flowWidth,flowHeight)-1;
    if(any(q<0) || any(q>float2(limit-1)) || any(c>=limit)) return false;
    if(!sameSurface(z,depthBefore.Load(int3(c,0)))) return false;
    float4 local, old;
    [unroll] for(int i=0;i<4;++i) {
        int2 step=int2(i&1,i>>1);
        if(!sameSurface(z,depthBefore.Load(int3(prev+step,0))) ||
           !sameSurface(z,depthNow.Load(int3(c+step,0)))) return false;
        local[i]=lumaNow.Load(int3(c+step,0));
        old[i]=lumaBefore.Load(int3(prev+step,0));
    }
    if(!all(isfinite(local)) || !all(isfinite(old)) || any(abs(local-old)>0.012)) return false;
    if(!needCorner) return true;
    float2 a=float2(local.y-local.x,local.z-local.x);
    float2 b=float2(local.w-local.z,local.w-local.y);
    float det=a.x*b.y-a.y*b.x;
    return det*det > 0.0016 * (dot(a,a)+dot(b,b));
}

float4 repairAt(int2 c, float4 raw, float mask) {
    if(!all(isfinite(raw)) || raw.w<0 || raw.w>=0.2 || raw.z<0 || raw.z>1 ||
       any(abs(raw.xy)>float2(width,height)) || !(mask>=0.75)) return 0;
    float z=depthNow.Load(int3(c,0));
    if(!(z>0 && z<5e5)) return 0;
    float2 v;
    if(trustedPair(c,int2(1,0),z,v) && matchesHistory(c,v,z,false)) return float4(v,z,1);
    if(trustedPair(c,int2(0,1),z,v) && matchesHistory(c,v,z,false)) return float4(v,z,1);
    if(matchesHistory(c,raw.xy,z,true)) return float4(raw.xy,z,2);
    return 0;
}

// Each byte counts at most 64 lanes, so adding the packed fields cannot carry
// into an adjacent counter. Keep this bound in sync with the thread-group size.
groupshared uint invalidStructureEvidence[64];
groupshared uint rejectedUnreliable[64];
[numthreads(8,8,1)] void main(uint3 p : SV_DispatchThreadID, uint gi : SV_GroupIndex) {
    const bool inside=p.x<width && p.y<height;
    float2 v=float2(0,0);
    bool validMotion=true;
    if(inside){
        // F5's guide is already full-resolution, in pixels, current -> previous.
        // Keep the NR guide unchanged: confidence selects MFG admission, not a different vector field.
        v=sourceMotion.Load(int3(p.xy,0)).xy;
        validMotion=all(isfinite(v)) && all(abs(v)<=float2(width,height));
        if(measure==0) targetMotion[p.xy]=validMotion ? v : float2(0,0);
    }
    // Uniform for the whole dispatch. Optional counter/readback allocation may fail while NR still works.
    if(measure==0)return;
    // Exact 2:1 mapping shares each calculation between four output pixels.
    // At other sizes, use the address computed by the original classifier.
    bool halfGrid=(width==2*flowWidth && height==2*flowHeight);
    uint tile=(gi/16)*4+((gi%8)/2);
    if(halfGrid) {
        if((gi&9)==0) {
            int2 c=int2(p.xy/2);
            float4 raw=inside ? rawFlow.Load(int3(c,0)) : 0;
            float mask=inside ? trustMask.Load(int3(c,0)) : 0;
            cellFlow[tile]=raw; cellMask[tile]=mask;
            cellRepair[tile]=(inside && haveDepthPair!=0) ? repairAt(c,raw,mask) : 0;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    uint classifications=0, rejectionCounts=0;
    if(inside){
        uint fx=min(p.x*flowWidth/width,flowWidth-1);
        uint fy=min(p.y*flowHeight/height,flowHeight-1);
        float4 raw=halfGrid ? cellFlow[tile] : rawFlow.Load(int3(fx,fy,0));
        float rejected=halfGrid ? cellMask[tile] : trustMask.Load(int3(fx,fy,0));
        bool valid=validMotion && all(isfinite(raw)) && all(abs(raw.xy)<=float2(width,height)) &&
            isfinite(rejected) && raw.z>=0 && raw.z<=1 && raw.w>=0 && raw.w<=1 && rejected>=0 && rejected<=1;
        classifications=valid ? 0u : 1u;
        if(valid){
            // .z is structure; .w is vector support. Low structure alone is never a rejection.
            classifications=(raw.z<0.05 ? 0x100u : 0u) | (raw.w<0.2 ? 0x10000u : 0u);
            bool unresolved=raw.w<0.2 && rejected>=0.75;
            bool repaired=false;
            if(unresolved && haveDepthPair!=0) {
                float4 pick;
                if(halfGrid) pick=cellRepair[tile]; else pick=repairAt(int2(fx,fy),raw,rejected);
                if(pick.w>0) {
                    float nearZ=nearDepth.Load(int3(p.xy,0));
                    float2 prevPixel=float2(p.xy)+pick.xy;
                    bool guideClose=all(abs(v-pick.xy)<=0.5);
                    if(nearZ>0 && nearZ<=1 && sameSurface(1.0/nearZ,pick.z) &&
                       all(prevPixel>=0) && all(prevPixel<=float2(width-1,height-1)) &&
                       (guideClose || (pick.w==1 && all(abs(v-pick.xy)<=4)))) {
                        if(pick.w==1) v=pick.xy;
                        unresolved=false; repaired=true;
                    }
                }
            }
            rejectionCounts=(rejected>=0.75 ? 1u : 0u) | (unresolved ? 0x100u : 0u) | (repaired ? 0x10000u : 0u);
        }
        targetMotion[p.xy]=validMotion ? v : float2(0,0);
        if(writeFg!=0) {
            bool unknown=!valid || (rejectionCounts & 0x100u)!=0;
            fgMotion[p.xy]=unknown ? float2(0,0) : v;
        }
    }
    invalidStructureEvidence[gi]=classifications;
    rejectedUnreliable[gi]=rejectionCounts;
    GroupMemoryBarrierWithGroupSync();
    for(uint stride=32;stride>1;stride>>=1){
        if(gi<stride){
            invalidStructureEvidence[gi]+=invalidStructureEvidence[gi+stride];
            rejectedUnreliable[gi]+=rejectedUnreliable[gi+stride];
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(gi==0){
        // Lane zero is at the top left of the group, including partial edge groups.
        const uint pixels=min(8u,width-p.x)*min(8u,height-p.y);
        const uint a=invalidStructureEvidence[0]+invalidStructureEvidence[1];
        const uint b=rejectedUnreliable[0]+rejectedUnreliable[1];
        const uint invalid=a&255u, lowStructure=(a>>8)&255u, weakEvidence=a>>16;
        const uint rejected=b&255u, unreliable=(b>>8)&255u, repaired=b>>16;
        uint previous;
        statistics.InterlockedAdd(0,pixels,previous);
        if(invalid) statistics.InterlockedAdd(4,invalid,previous);
        if(lowStructure) statistics.InterlockedAdd(8,lowStructure,previous);
        if(weakEvidence) statistics.InterlockedAdd(12,weakEvidence,previous);
        if(rejected) statistics.InterlockedAdd(16,rejected,previous);
        if(unreliable) {
            statistics.InterlockedAdd(20,unreliable,previous);
            if(writeFg!=0) statistics.InterlockedAdd(28,unreliable,previous);
        }
        if(repaired) statistics.InterlockedAdd(24,repaired,previous);
    }
}
