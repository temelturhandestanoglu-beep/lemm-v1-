// Development-only alternatives for the brightness limit. Test host passes only
// the frame and the NR result to Surface, never the target or the injection mask.
float3 GuardSide(int2 p, float3 f, float3 e, bool hdr)
{
    const float3 Y = float3(.2126, .7152, .0722);
    float y = dot(f,Y), lift = dot(e-f,Y);
    float unit = hdr ? max(y, .01) : 1;
    [branch] if (lift <= unit * (2./255.) || y < 0.) return e;
    float best = 0.;
    float3 limit = e;
    int2 end = int2(w-1,h-1);
    // A: short opposing pair. B: look across narrow and wide silhouettes,
    // confirm that the edit continues along a tangent on the same material.
    [loop] for (int k=0; k<AXES; ++k) {
        int2 d = Ring(k & 7,3);
        d = int2(sign(float2(d)));
        int r = k < 8 ? 7 : 18;
        int2 a = clamp(p+d*r,0,end);
        int2 b = clamp(p-d*r,0,end);
        float3 fa = frame.Load(int3(a,0)).rgb;
        float3 fb = frame.Load(int3(b,0)).rgb;
        float same = max(max(abs(fa.r-f.r),abs(fa.g-f.g)),abs(fa.b-f.b));
        float contrast = abs(dot(fb-f,Y));
        if (same > unit*5./255. || contrast < unit*.12) continue;
        float3 base = answer.Load(int3(a,0)).rgb-fa;
        float excess = lift-dot(base,Y);
        if (excess <= max(best,unit*.5/255.) || any(e-f-base < -unit/255.)) continue;
#if AXES > 8
        int2 t = int2(-d.y,d.x);
        float support = 0.;
        [unroll] for (int s=-1; s<=1; s+=2) {
            int2 q = clamp(p+s*t,0,end);
            float3 g = frame.Load(int3(q,0)).rgb;
            float dl = dot(answer.Load(int3(q,0)).rgb-g-base,Y);
            if (abs(dot(g-f,Y)) < unit*.03 && dl >= .45*excess) support += 1.;
        }
        if (support < 1.) continue;
        // Reject a lone low reference, a second crossing or a real narrow peak.
        int2 c = clamp(a + d*2,0,end);
        float3 fc = frame.Load(int3(c,0)).rgb;
        float3 dc = answer.Load(int3(c,0)).rgb - fc;
        if (any(abs(dc-base)>unit*2./255.) || any(abs(fc-f)>unit*6./255.)) continue;
        base = max(base,dc);
#endif
        // Only reverse the positive excess, preserving the same-side RGB edit.
        limit = min(e,max(0.,f+base));
        best = excess;
    }
    return limit;
}

#if CONSENSUS
// Lab variant C. The solver below never receives the geometric mask. A normal
// NR colour transform can differ across the discontinuity. Require repeated
// reference edits from the centre material and reject drift between them.
float3 Consensus(int2 p, float3 f, float3 e, bool hdr)
{
    const float3 Y = float3(.2126,.7152,.0722);
    float y = dot(f,Y), lift = dot(e-f,Y);
    float unit = hdr ? max(.02,y) : 1.;
    [branch] if (lift <= 0. || y < 0.) return e;
    float3 result = e;
    float excess = 0.;
    int2 end = int2(w-1,h-1);
    [loop] for (int k=0; k<8; k++) {
        int2 v = int2(sign(float2(Ring(k,3))));
        int2 a = clamp(p+v*18,0,end);
        int2 b = clamp(p-v*18,0,end);
        float3 fa = frame.Load(int3(a,0)).rgb;
        float3 fb = frame.Load(int3(b,0)).rgb;
        if (any(abs(fa-f) > unit*.001) || abs(dot(fb-f,Y)) < unit*.10) continue;
        float3 da = answer.Load(int3(a,0)).rgb-fa;
        float residual = lift-dot(da,Y);
        if (residual <= max(excess,unit*.0001) || any(e-f-da < -unit*.001)) continue;
        int2 normal = int2(-v.y,v.x);
        int support = 0;
        [unroll] for(int j=-1;j<=1;j+=2) {
            int2 q = clamp(a+normal*j*2,0,end);
            float3 fq = frame.Load(int3(q,0)).rgb;
            float3 dq = answer.Load(int3(q,0)).rgb-fq;
            if (all(abs(fq-f)<unit*.001) && all(abs(dq-da)<unit*.001)) support++;
        }
        if (support<2) continue;
        // Use an 8-neighbour tangent check even for a thin slanted silhouette.
        bool along = false;
        [unroll] for (int m=0;m<8;m++) {
            int2 q = clamp(p+int2(sign(float2(Ring(m,3)))),0,end);
            float3 fq = frame.Load(int3(q,0)).rgb;
            float3 dq = answer.Load(int3(q,0)).rgb-fq;
            along = along || (any(p!=q) && all(abs(fq-f)<unit*.001) && dot(dq-da,Y)>unit*.0001);
        }
        if (!along) continue;
        result = min(e,max(0.,f+da));
        excess = residual;
    }
    return result;
}
#endif
