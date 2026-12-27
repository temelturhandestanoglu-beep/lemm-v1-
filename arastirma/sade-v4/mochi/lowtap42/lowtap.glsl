// Receiver-local experiment for the 32-lane native RDNA2 pre and post.
// Compile with BASIC, BALLOT and SHUFFLE, k=32. No descriptor or image writes.
// All centres below are zero-based integer texel indices.
float lt42size(vec3 v) {
    return max(abs(v.x), max(abs(v.y), abs(v.z)));
}
bool lt42finite(vec3 v) {
    return !any(isnan(v)) && !any(isinf(v));
}
bool lt42inside(vec2 p, vec2 extent) {
    return all(greaterThanEqual(p, vec2(0.0))) && all(lessThan(p, extent));
}
vec2 lt42motion(sampler2D motionTex, vec2 p, vec2 extent) {
    vec2 at = ((p + 0.5) / extent) * nr_temporal[2].xy + nr_temporal[2].zw;
    return textureLod(motionTex, at, 0.0).xy * nr_temporal[0].yz * extent;
}
vec3 lt42recipient(sampler2D pic, sampler2D motionTex, sampler2D historyTex,
                   vec2 uv, vec2 mv, vec2 extent, vec3 x, vec3 h) {
    if (gl_SubgroupSize != 32u) return h;
    uint lane = gl_SubgroupInvocationID;
    uint groupMask = 15u << (lane & 28u);
    vec2 p = floor(uv * extent);
    float gap = lt42size(h-x);
    // One unit of network residual in the original base + 0.25 * residual domain.
    bool suspect = gap > 0.25 && lt42finite(h) && lt42finite(x)
        && all(equal(mv, vec2(0.0))) && lt42inside(p, extent)
        && all(equal(vec2(textureSize(pic, 0)), extent))
        && all(equal(vec2(textureSize(historyTex, 0)), extent));
    // Each suspicious lane probes one direction, one native feature tile away.
    float r = (lane & 1u) == 0u ? 8.0 : -8.0;
    vec2 axis = (lane & 2u) == 0u ? vec2(r, 0.0) : vec2(0.0, r);
    vec2 proposal = vec2(0.0);
    [[dont_flatten]] if (suspect && lt42inside(p + axis, extent)) {
        vec2 v = lt42motion(motionTex, p + axis, extent); // read 1
        if (all(lessThan(abs(v), extent)) && dot(v,axis) < 0.0)
            proposal = roundEven(-v);
    }

    // Pre can pad edge lanes. Post can skip them. Obtain participation at this
    // exact call site, after the conditional load. No shuffle of an absent lane.
    uint votes = subgroupBallot(any(notEqual(proposal, vec2(0.0)))).x;
    uint cohort = subgroupBallot(true).x & groupMask;
    uint offers = mix(0u, votes & cohort, cohort == groupMask);
    uint src = mix(lane, uint(findLSB(offers)), offers != 0u);
    vec2 d = subgroupShuffle(proposal, src);

    vec2 owner = p+d, witness = p-d;
    vec3 edit = vec3(0.0);
    bool accepted = false;
    [[dont_flatten]] if (suspect && offers != 0u && lt42inside(owner, extent) && lt42inside(witness, extent)) {
        vec2 u = lt42motion(motionTex, owner, extent); // read 2
        // Check the actual second address, not just a neighbour's proposal.
        [[dont_flatten]] if (all(lessThan(abs(u+d), vec2(0.5))) &&
                            all(greaterThanEqual(owner+u,vec2(0.0))) &&
                            all(lessThanEqual(owner+u,extent-1.0))) {
            vec3 xw = texelFetch(pic, ivec2(witness), 0).rgb; // read 3
            [[dont_flatten]] if (lt42finite(xw) && 4.0 * lt42size(xw-x) < gap) {
                vec3 hw = texelFetch(historyTex, ivec2(witness), 0).rgb; // read 4
                edit = hw-xw;
                accepted = lt42finite(edit) && 4.0 * lt42size(edit) < gap
                    && all(greaterThanEqual(x+edit,vec3(0.0))) && all(lessThanEqual(x+edit,vec3(1.0)));
            }
        }
    }

    // A distinct adjacent receiver must agree. The two votes are local to this
    // branch instance. The absent-peer path reads self and cannot repair.
    uint approved = subgroupBallot(accepted).x;
    uint participating = subgroupBallot(true).x & groupMask;
    uint paired = (3u << (lane & 30u));
    uint valid = mix(0u, approved & participating, participating == groupMask);
    uint neighbour = mix(lane, lane ^ 1u, (valid & paired) == paired);
    vec4 other = subgroupShuffle(vec4(p,d), neighbour);
    vec3 corroboration = subgroupShuffle(edit, neighbour);
    vec2 dp = abs(other.xy-p);
    if (accepted && neighbour != lane && dp.x+dp.y == 1.0 && all(equal(d,other.zw))
        && dot(edit,corroboration) >= 0.0 && 4.0 * lt42size(edit-corroboration) < gap)
        return x+edit;
    return h;
}
