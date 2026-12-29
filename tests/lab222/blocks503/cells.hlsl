// Test only. In each cell, the nearest valid surface represents the history.
// Partial groups participate in both barriers. The original guides and colour
// remain at their own resolution. Never blend across a depth/motion mismatch.
groupshared float3 surface[64];
groupshared uint chosen[64/(BLOCK*BLOCK)];
groupshared uint timer[64/(BLOCK*BLOCK)];
[numthreads(8,8,1)]
void ReduceGhost503(uint3 id:SV_DispatchThreadID, uint lane:SV_GroupIndex)
{
    int2 p=int2(id.xy);
    uint loc=lane%8/BLOCK+(lane/8/BLOCK)*(8/BLOCK);
    int2 base=int2(uint2(p)/BLOCK*BLOCK);
    float z;
    float2 mv;
    bool usable=guide503(p,z,mv);
    surface[lane]=usable ? float3(z,mv) : float3(0,0,0);
    GroupMemoryBarrierWithGroupSync();

    if (all(p==base))
    {
        uint pick=lane;
        float nearest=0;
        [unroll] for(uint y=0;y<BLOCK;y++)
        [unroll] for(uint x=0;x<BLOCK;x++)
        {
            uint candidate=lane+8*y+x;
            float d=surface[candidate].x;
            if(d>nearest) { nearest=d; pick=candidate; }
        }
        int2 a=base+int2((pick-lane)%8,(pick-lane)/8);
        float2 v=surface[pick].yz;
        uint t=0;
        uint2 packed=0;
        if(nearest>0)
        {
            t=age503(a,nearest,v);
            packed=uint2((asuint(nearest)&~7u)|t, f32tof16(v.x)|(f32tof16(v.y)<<16));
        }
        chosen[loc]=pick;
        timer[loc]=t;
        if(inside503(base)) NextGuide[uint2(base)/BLOCK]=packed;
    }
    GroupMemoryBarrierWithGroupSync();

    uint ow,oh;
    Output.GetDimensions(ow,oh);
    if(id.x>=ow || id.y>=oh) return;
    float4 value=Answer.Load(int3(p,0));
    uint age=timer[loc];
    [branch] if(usable && age>0)
    {
        float3 picked=surface[chosen[loc]];
        float gate=max(.75,2.0*size.y/1080.0);
        float eps=max(2.0/65535.0,max(z,picked.x)/65536.0);
        if(abs(z-picked.x)<=max(z,picked.x)*.05+eps && square503(mv-picked.yz)<=gate*gate)
        {
            float3 src=Original.Load(int3(p,0)).rgb;
            if(all(isfinite(src)) && all(abs(src)<=65504.0))
                value.rgb=lerp(value.rgb,src,float(age)*.15625);
        }
    }
    Output[p]=value;
}
