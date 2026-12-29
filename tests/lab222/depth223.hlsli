// Diagnostic only. The host can pack registered synthetic Z in F.a because
// the unchanged production Surface takes alpha only from the real NR answer.
// Negative F.a marks an explicitly unavailable guide. No other auxiliary data.
#ifndef SCREEN_RADIUS
#define SCREEN_RADIUS 18
#endif
float3 EdgeLine(int2 p, float3 f, float3 e, bool hdr)
{
    const float3 Y = float3(.2126,.7152,.0722);
    int2 end = int2(w-1,h-1);
    float z = frame.Load(int3(p,0)).a;
    bool depth = z >= 0.;
    float unit = hdr ? max(.01,dot(f,Y)) : 1.;
    float3 edit = e-f;
    if (dot(edit,Y) <= 2./255.*unit || any(f<0.)) return e;
    // Estimate the edge normal at two distances. In the guide path accept
    // only a real discontinuity of the *guide*. No sampling from its far side.
    float best=0.;
    float3 result=e;
    [loop] for (int j=0; j<8; j++) {
        int2 dir=int2(sign(float2(Ring(j,3))));
        int2 a=clamp(p+dir*SCREEN_RADIUS,0,end);
        int2 b=clamp(p-dir*SCREEN_RADIUS,0,end);
        float4 other=frame.Load(int3(b,0));
        float4 mat=frame.Load(int3(a,0));
        float gap = abs(dot(other.rgb-f,Y));
        if (depth ? (abs(z-other.a)<.12 || abs(z-mat.a)>.01) : gap<.09*unit) continue;
        if (any(abs(mat.rgb-f)>unit*.065)) continue;
        float3 base=answer.Load(int3(a,0)).rgb-mat.rgb;
        float3 surplus=edit-base;
        if (any(surplus < -unit/255.) || dot(surplus,Y)<=max(best,unit*2./255.)) continue;
        // A neutral secondary rim below the brighter surface is ambiguous,
        // even with Z. Deliberately preserve it.
        if (dot(e,Y)<=dot(other.rgb,Y) &&
            max(surplus.r,max(surplus.g,surplus.b))-min(surplus.r,min(surplus.g,surplus.b))<unit*.02) continue;
        int2 tangent=int2(-dir.y,dir.x);
        int refs=0, continuity=0;
        [unroll] for (int t=-1;t<=1;t+=2) {
            int2 q=clamp(a+t*tangent*3,0,end);
            float4 m=frame.Load(int3(q,0));
            float3 d=answer.Load(int3(q,0)).rgb-m.rgb;
            if (all(abs(m.rgb-f)<unit*.065) && (!depth||abs(m.a-z)<.01) &&
                all(abs(base-d)<=unit*1.1/255.)) {
                base=max(base,d);
                refs++;
            }
            q=clamp(p+t*tangent,0,end);
            m=frame.Load(int3(q,0));
            d=answer.Load(int3(q,0)).rgb-m.rgb-base;
            if (any(p!=q) && all(abs(m.rgb-f)<unit*.065) && (!depth||abs(m.a-z)<.01) &&
                dot(d,Y)>.35*dot(surplus,Y)) continuity++;
        }
        if (refs!=2 || continuity==0) continue;
        // A second material on the same ray invalidates the reference.
        float4 mid=frame.Load(int3(clamp(p+dir*(SCREEN_RADIUS/2),0,end),0));
        if (any(abs(mid.rgb-f)>unit*.07) || (depth&&abs(mid.a-z)>.01)) continue;
        result=min(e,max(0.,f+base));
        best=dot(surplus,Y);
    }
    return result;
}
