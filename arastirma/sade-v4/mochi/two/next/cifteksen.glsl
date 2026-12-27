// Draft only. Replace display.glsl in an isolated fixed 2.00 experiment.
// Uses the existing four axial addresses after find_around(), in_group() only.
// Input RGB units are normalized. The fresh measurement is always kept.
float axisPeak(vec3 x) {
    vec3 a = abs(x);
    return max(a.r,max(a.g,a.b));
}
float axisGate(vec3 x, float width) {
    return 1. - smoothstep(width,2.*width,axisPeak(x));
}
float axisEnd(uint at, vec3 x, vec3 n, out vec3 d) {
    const float code = 1./255.;
    vec4 j=now_at(at);
    d=vec3(0.);
    if (!(j.a>0.)) return 0.;
    vec3 xt,gt;
    seen_at(at,xt,gt);
    vec3 change=j.rgb-own_at(at).rgb;
    d=(gt+.5*change)-j.rgb;
    return j.a*j.a*axisGate(change,2.*code)*axisGate(xt-x,8.*code)*axisGate(j.rgb-n,4.*code);
}
float axisPair(uint a, uint b, vec3 x, vec3 n, out vec3 d) {
    vec3 da,db;
    float p=axisEnd(a,x,n,da);
    float q=axisEnd(b,x,n,db);
    d=.5*(da+db);
    return min(p,q)*axisGate(da-db,2./255.);
}
vec3 estimateTwo(vec3 x, vec3 fresh, vec3 stored) {
    vec4 n=now_at(g_place[0]);
    vec3 horizontal,vertical;
    float p=axisPair(g_place[5],g_place[6],x,n.rgb,horizontal);
    float q=axisPair(g_place[7],g_place[8],x,n.rgb,vertical);
    vec3 d=vec3(0.);
    if (p+q>0.) d=(p*horizontal+q*vertical)/(p+q);
    float bound=4./255.+axisPeak(n.rgb);
    float w=(max(p,q)-min(p,q)*(1.-axisGate(horizontal-vertical,2./255.)))*axisGate(d,bound);
    vec3 prediction=fresh+w*d;
    vec2 mv=g_moves*pc.mscale;
    vec2 xy=vec2(gl_GlobalInvocationID.xy)+.5+mv;
    bool good=valid_move(mv) && all(greaterThanEqual(xy,vec2(0.)))
              && all(lessThan(xy,vec2(pc.size))) && n.a>0.;
    if (!good) return prediction;
    vec3 change=n.rgb-own_at(g_place[0]).rgb;
    vec3 h=stored+.5*change;
    vec3 r=h-n.rgb;
    float c=n.a*n.a*axisGate(change,2./255.)*axisGate(r,bound)
            *(.5*(1.-w)+w*axisGate(r-d,2./255.));
    return c*h+(1.-c)*prediction;
}
