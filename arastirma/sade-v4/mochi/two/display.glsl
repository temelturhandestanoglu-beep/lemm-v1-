// Experimental fixed-strength 2.00 display. Inputs are normalised RGB.
// The temporal observation is independent of any other display program.
float confidenceTwo(vec3 n, vec3 delta, float t) {
    float sigma2 = 3.0 / (255.0*255.0) + dot(n,n) * (1.0/16.0);
    return (t*t) * (sigma2 / (sigma2 + dot(delta,delta)));
}

vec3 estimateTwo(vec3 x, vec3 fresh, vec3 stored) {
    vec4 n = now_at(g_place[0]);
    vec2 motion = g_moves * pc.mscale;
    vec2 xy = vec2(gl_GlobalInvocationID.xy) + .5 + motion;
    bool good = valid_move(motion) && all(greaterThanEqual(xy,vec2(0.)))
                && all(lessThan(xy,vec2(pc.size))) && n.a > 0.;
    float c = 0.;
    vec3 h = vec3(0.);
    if (good) {
        vec3 delta = n.rgb - own_at(g_place[0]).rgb;
        c = confidenceTwo(n.rgb,delta,n.a);
#ifdef ARALIK
        h = stored + .5 * delta;
#else
        h = stored;
#endif
    }
    if (c == 1.) return h;
    vec3 prediction = fresh;
#ifdef ARALIK
    vec3 sum = vec3(0.);
    float mass = 1.;
    float spread = 3. / (255.*255.) + dot(n.rgb,n.rgb);
    [[dont_unroll]] for (int i = 1; i < 9; ++i) {
        uint at = g_place[i];
        vec4 j = now_at(at);
        if (!(j.a > 0.)) continue;
        vec3 xj, gj;
        seen_at(at,xj,gj);
        vec3 dj = j.rgb - own_at(at).rgb;
        vec3 residual = (gj + .5*dj) - j.rgb;
        vec3 dx = (255./8.) * (xj-x), dn = (255./4.) * (j.rgb-n.rgb);
        float distance2 = 1. + dot(dx,dx) + dot(dn,dn);
        float w = confidenceTwo(j.rgb,dj,j.a) / (distance2 * distance2);
        w *= spread / (spread + dot(residual,residual));
        mass += w;
        sum += w*residual;
    }
    prediction += sum/mass;
#endif
    return c*h + (1.-c)*prediction;
}
