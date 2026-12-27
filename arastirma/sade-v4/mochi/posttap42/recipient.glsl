// Diagnostic only. All coordinates below are in the current working grid.
// Source RGB, motion, the five-tap reconstruction and network weights are untouched.
// A second current surface must actually land in this history cell.
float pt42norm(vec3 v) {
    if (any(isnan(v)) || any(isinf(v))) return -1.0;
    return max(abs(v.x), max(abs(v.y), abs(v.z)));
}
bool pt42same(vec2 d) {
    return all(lessThan(abs(d), vec2(0.5)));
}
bool pt42inside(vec2 p, vec2 extent) {
    return all(greaterThanEqual(p, vec2(0.5))) && all(lessThanEqual(p, extent - 0.5));
}
vec2 pt42flow(sampler2D flow, vec2 p, vec2 extent) {
    vec2 at = (p / extent) * nr_temporal[2].xy + nr_temporal[2].zw;
    return textureLod(flow, at, 0.0).xy * nr_temporal[0].yz * extent;
}
vec3 pt42recipient(sampler2D pic, sampler2D flow, sampler2D historyTex,
                   vec2 uv, vec2 mv, vec2 extent, vec3 x, vec3 h) {
    const float ulp = 1.0 / 2048.0; // binary16 spacing immediately below 1
    float distance0 = pt42norm(h - x);
    if (!(distance0 > 4.0 * ulp) || any(notEqual(vec2(textureSize(pic, 0)), extent))) return h;
    vec2 p = floor(uv * extent) + 0.5;
    vec2 v = mv * extent;
    vec2 q = p + v;
    if (!pt42inside(q, extent)) return h;
    // One pixel and one eight-pixel feature tile seed the inverse displacement.
    // The owner's location and both witness offsets come from flow, not tile size.
    for (int j = 0; j < 8; ++j) {
        float r = (j < 4 ? 1.0 : 8.0) * ((j & 1) == 0 ? 1.0 : -1.0);
        vec2 probe = p + ((j & 2) == 0 ? vec2(r, 0.0) : vec2(0.0, r));
        if (!pt42inside(probe, extent)) continue;
        vec2 d = roundEven(v - pt42flow(flow, probe, extent));
        if (all(equal(d, vec2(0.0)))) continue;
        vec2 c = p + d, a = p - d, b = a - d;
        if (!pt42inside(c, extent) || !pt42inside(b, extent)) continue;
        if (!pt42same(c + pt42flow(flow, c, extent) - q)) continue;
        vec3 xc = texelFetch(pic, ivec2(c), 0).rgb;
        float ownerDistance = pt42norm(xc - h);
        if (ownerDistance < 0.0) continue;
        float radius = max(ulp, ownerDistance);
        if (!(4.0 * radius < distance0)) continue;
        vec3 xa = texelFetch(pic, ivec2(a), 0).rgb;
        vec3 xb = texelFetch(pic, ivec2(b), 0).rgb;
        float da = pt42norm(xa - x), db = pt42norm(xb - x);
        if (min(da, db) < 0.0) continue;
        radius = max(radius, max(da, db));
        if (!(4.0 * radius < distance0)) continue;
        vec2 va = pt42flow(flow, a, extent), vb = pt42flow(flow, b, extent);
        if (!pt42same(va - v) || !pt42same(vb - v) ||
            !pt42inside(a + va, extent) || !pt42inside(b + vb, extent)) continue;
        vec3 ea = nr_history_5tap(historyTex, a + va, vec2(0.5), extent - 0.5, 1.0 / extent) - xa;
        vec3 eb = nr_history_5tap(historyTex, b + vb, vec2(0.5), extent - 0.5, 1.0 / extent) - xb;
        radius = max(radius, max(pt42norm(ea - eb), max(pt42norm(ea), pt42norm(eb))));
        if (!(4.0 * radius < distance0) || !(dot(ea, eb) >= 0.0)) continue;
        // One whole measured vector. No channel clamp, filter or gain change.
        vec3 corrected = x + (da <= db ? ea : eb);
        if (all(greaterThanEqual(corrected, vec3(0.0))) &&
            all(lessThanEqual(corrected, vec3(1.0)))) return corrected;
    }
    return h;
}
