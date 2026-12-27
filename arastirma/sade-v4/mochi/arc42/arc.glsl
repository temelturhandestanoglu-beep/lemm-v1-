// One-step colour transport in signed linear residual coordinates. Fixed strength 2.
vec3 estimateTwo(vec3 x, vec3 fresh, vec3 stored) {
    vec4 n = now_at(g_place[0]);
    vec2 motion = g_moves * pc.mscale;
    vec2 xy = vec2(gl_GlobalInvocationID.xy) + .5 + motion;
    if (!valid_move(motion) || any(lessThan(xy,vec2(0.))) ||
        any(greaterThanEqual(xy,vec2(pc.size))) || !(n.a>0.)) return fresh;
    vec3 old = own_at(g_place[0]).rgb;
    float noise = 3. / (255.*255.);
    float prior2 = dot(old,old), now2 = dot(n.rgb,n.rgb);
    float jointArc = dot(old,n.rgb);
    // Half of the two-frame turn. Shrink the angle near zero or opposition.
    vec3 tangent = cross(old,n.rgb) / (noise+.5*(prior2+now2)+abs(jointArc));
    vec3 turn = tangent / (1.+sqrt(1.+dot(tangent,tangent)));
    vec3 spin = cross(turn,stored+cross(turn,stored));
    vec3 next = stored + (2./(1.+dot(turn,turn)))*spin;
    // Exactly preserve the measured norm at unit trust. Never mix opposing
    // vectors into a weaker colour at fractional trust.
    if (n.a>=1.) return next;
    vec3 u = mix(fresh,next,n.a);
    float r = mix(length(fresh),length(stored),n.a);
    return dot(u,u)>noise*1.e-6 ? u*(r*inversesqrt(dot(u,u))) :
                                 (n.a>.5 ? next : fresh);
}
