
Texture2D<float2> M:register(t0);Texture2D<float> D:register(t1);
RWTexture2D<float2> OM:register(u0);RWTexture2D<float> OD:register(u1);SamplerState smp:register(s0);
cbuffer C:register(b0){float2 scale;float2 limit;float2 gain;float2 inv;float2 source;float2 pad;};
// pad.x enables FG-only surface weighting; pad.y is the actual depth polarity.
float DepthProxy(float d) { return min(1.0f/max(pad.y>0.5f?d:1.0f-d,1e-6f),1e6f); }
float2 GuideMotion(float2 uv,float anchor)
{
    float2 baseline=M.SampleLevel(smp,uv,0);
    if(pad.x<0.5 || !isfinite(anchor) || anchor<0.0 || anchor>1.0) return baseline;
    float2 p=uv*source-0.5;
    int2 lo=int2(floor(p));
    int2 hi=int2(source)-int2(1,1);
    int2 taps[4]={clamp(lo,int2(0,0),hi),clamp(lo+int2(1,0),int2(0,0),hi),
                  clamp(lo+int2(0,1),int2(0,0),hi),clamp(lo+int2(1,1),int2(0,0),hi)};
    float depths[4];
    [unroll] for(int i=0;i<4;++i)
    {
        depths[i]=D.Load(int3(taps[i],0));
        if(!isfinite(depths[i]) || depths[i]<0.0 || depths[i]>1.0) return baseline;
    }
    // Preserve the original sampler arithmetic exactly on flat/synthetic surfaces.
    if(depths[0]==depths[1] && depths[0]==depths[2] && depths[0]==depths[3]) return baseline;
    float2 f=frac(p);
    float bilinear[4]={(1.0f-f.x)*(1.0f-f.y),f.x*(1.0f-f.y),(1.0f-f.x)*f.y,f.x*f.y};
    float here=DepthProxy(anchor),total=0.0;
    float2 sum=0.0;
    [unroll] for(int k=0;k<4;++k)
    {
        float there=DepthProxy(depths[k]);
        float rel=abs(there-here)/max(min(there,here),1e-6f);
        // Same relative-depth bandwidth as F5 GuideMotion. This resample must not
        // undo its surface separation by averaging foreground/background vectors.
        float weight=bilinear[k]*exp(-(rel*rel)/0.01f);
        sum+=M.Load(int3(taps[k],0))*weight;
        total+=weight;
    }
    if(!(total>0.0) || !isfinite(total) || !all(isfinite(sum))) return baseline;
    return sum/total;
}
[numthreads(8,8,1)]void main(uint3 id:SV_DispatchThreadID)
{
    uint ow,oh;OM.GetDimensions(ow,oh);
    if(id.x>=ow || id.y>=oh) return;
    float2 uv=min((id.xy+0.5)*inv*scale,limit);
    float depth=D.Load(int3(int2(uv*source),0));
    OM[id.xy]=GuideMotion(uv,depth)*gain;
    OD[id.xy]=depth;
}
