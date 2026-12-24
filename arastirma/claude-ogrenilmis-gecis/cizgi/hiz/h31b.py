"""h31b: 2., 4. ve 6. adimin okumalari da toplu"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h31a.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
def arasi(bas,son,yeni):
    global s
    assert s.count(bas)==1,(s.count(bas),bas[:90]); i=s.index(bas); j=s.index(son,i); s=s[:i]+yeni+s[j:]
# ---- 2. adim: bir yerin okumalari kullanilmadan once hep birlikte istenir
arasi("Place place_at(ivec2 c) {","void gather() {","""struct Seen { vec3 colour, answer, into; float trust, near; vec4 a, b; };   // (what the pictures hold at a place, before any of it is used)
Seen seen_there(ivec2 c) {
    Seen r;
    r.colour = imageLoad(Proxy, c).rgb; r.answer = imageLoad(Raw, c).rgb; r.trust = imageLoad(Trust, c).r; r.a = imageLoad(D0, c); r.b = imageLoad(D1, c);
    r.into = vec3(0.0); if (pc.slot != 0u) r.into = imageLoad(Put, c).rgb;
    r.near = 0.0; if ((pc.flags & 2147483648u) != 0u) r.near = imageLoad(DepthCur, c).r;
    return r;
}
Place place_of_seen(Seen r, ivec2 c) {
    Place q;
    q.colour = r.colour;
    q.n = halves(vec4(r.answer - (pc.slot == 0u ? clamp(r.colour, 0.0, 1.0) : r.into), clamp(r.trust, 0.0, 1.0)));   // (as the group keeps them)
    const vec4 own = pc.slot == 0u ? r.a : r.b, other = pc.slot == 0u ? r.b : r.a;
    q.was = other.rgb;
    q.late = halves(vec4(other.a > own.a ? joined_late(own.a, other.a, usable_there(c)) : own.a)).x;
    q.near = r.near;
    return q;
}
Place place_at(ivec2 c) { return place_of_seen(seen_there(c), c); }
""")
arasi("    for (int j = int(gl_LocalInvocationIndex); j < 453; j += 256) {","Place kept_at(int j, out float l, out float qq) {","""    ivec2 c[2], i[2];
    int g[2];
    bool in_it[2];
    Seen r[2];
    [[unroll]] for (int k = 0; k < 2; ++k) {
        const int j = int(gl_LocalInvocationIndex) + 256 * k;
        g[k] = j < 121 ? 0 : j < 185 ? 1 : j < 221 ? 2 : j < 257 ? 3 : 4;
        const int m = j - kPlace[g[k]], n = kWide[g[k]];
        i[k] = ivec2(m % n, m / n); c[k] = ivec2(cell_of(g[k]) * vec2(s_first[g[k]].xy + i[k] - 2));
        in_it[k] = j < 453 && together(g[k]) && all(greaterThanEqual(c[k], ivec2(0))) && all(lessThanEqual(c[k], last));
    }
    if (in_it[0]) r[0] = seen_there(c[0]);
    if (in_it[1]) r[1] = seen_there(c[1]);
    [[unroll]] for (int k = 0; k < 2; ++k) {
        if (!in_it[k]) continue;
        const Place q = place_of_seen(r[k], c[k]);
        const uint at = 9u * (gl_LocalInvocationIndex + 256u * uint(k));
        s_mem[at] = packHalf2x16(q.n.rg); s_mem[at + 1u] = packHalf2x16(q.n.ba);
        s_mem[at + 2u] = packHalf2x16(q.colour.rg); s_mem[at + 3u] = packHalf2x16(vec2(q.colour.b, q.late));
        s_mem[at + 4u] = packHalf2x16(q.was.rg); s_mem[at + 5u] = floatBitsToUint(q.was.b);
        s_mem[at + 6u] = floatBitsToUint(q.near); s_mem[at + 7u] = floatBitsToUint(dot(q.colour, vec3(.2126, .7152, .0722)));
        s_mem[at + 8u] = floatBitsToUint(dot(q.n.rgb + q.was, q.n.rgb + q.was));
        // (a bit for every place that counts: in the picture; for the settled wall also usable, and seen settled by both passes)
        if (g[k] == 4 || (q.n.a >= 0.5 && q.late < 0.5)) atomicOr(s_mem[kRows + uint(kRow[g[k]] + i[k].y)], 1u << i[k].x);
    }
}
""")
d("""    float usable = 1.0, late = 0.0;
    for (int k = 0; k < 9; ++k) usable = min(usable, texelFetch(L4, clamp(at * n / 2 + ivec2(k % 3, k / 3) - 1, ivec2(0), last4), 0).a);
    for (int k = 0; k < (n + 2) * (n + 2); ++k) late = max(late, imageLoad(StableCur, clamp(at * n + ivec2(k % (n + 2), k / (n + 2)) - 1, ivec2(0), row - 1) + ivec2(row.x, 0)).a);
""","""    float usable = 1.0, late = 0.0, a[9], b[16];
    [[unroll]] for (int k = 0; k < 9; ++k) a[k] = texelFetch(L4, clamp(at * n / 2 + ivec2(k % 3, k / 3) - 1, ivec2(0), last4), 0).a;
    [[unroll]] for (int k = 0; k < (n + 2) * (n + 2); ++k) b[k] = imageLoad(StableCur, clamp(at * n + ivec2(k % (n + 2), k / (n + 2)) - 1, ivec2(0), row - 1) + ivec2(row.x, 0)).a;
    [[unroll]] for (int k = 0; k < 9; ++k) usable = min(usable, a[k]);
    [[unroll]] for (int k = 0; k < (n + 2) * (n + 2); ++k) late = max(late, b[k]);
""")
d("""        for (int k = 0; k < some; ++k) {
            const ivec2 c = min(from + ivec2(k % wide_, k / wide_), last);
            const vec4 q = vec4(keep ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb, depth ? imageLoad(DepthCur, c).r : 0.0);
            const float l = dot(q.rgb, Y);
            lohi = vec4(min(lohi.x, l), max(lohi.y, l), lohi.z + l, lohi.w + l * l); sum += q; by += l * q;
        }
""","""        for (int k = 0; k < some; k += 16) {   // (sixteen pixels at a time asked for together)
            vec4 q[16];
            if (keep) { [[unroll]] for (int i = 0; i < 16; ++i) q[i] = vec4(imageLoad(Proxy, min(from + ivec2((k + i) % wide_, (k + i) / wide_), last)).rgb, 0.0); }
            else { [[unroll]] for (int i = 0; i < 16; ++i) q[i] = vec4(imageLoad(Base, min(from + ivec2((k + i) % wide_, (k + i) / wide_), last)).rgb, 0.0); }
            if (depth) [[unroll]] for (int i = 0; i < 16; ++i) q[i].a = imageLoad(DepthCur, min(from + ivec2((k + i) % wide_, (k + i) / wide_), last)).r;
            [[unroll]] for (int i = 0; i < 16; ++i) {
                const float l = dot(q[i].rgb, Y);
                lohi = vec4(min(lohi.x, l), max(lohi.y, l), lohi.z + l, lohi.w + l * l); sum += q[i]; by += l * q[i];
            }
        }
""")
d("""            for (int q = 0; q < 64; ++q) {
                const ivec2 c = min(to + ivec2(q & 7, q >> 3), last);
                const vec4 v = vec4(imageLoad(Proxy, c).rgb, depth ? imageLoad(DepthCur, c).r : 0.0);
                const float l = dot(v.rgb, Y), w = max(1.0 - abs(l - me) / apart, 0.0);
                sum += w * vec4(v.rgb + (me - l), v.a); count += w;
            }
""","""            for (int q = 0; q < 64; q += 16) {
                vec4 v[16];
                [[unroll]] for (int i = 0; i < 16; ++i) v[i] = vec4(imageLoad(Proxy, min(to + ivec2(i & 7, (q + i) >> 3), last)).rgb, 0.0);
                if (depth) [[unroll]] for (int i = 0; i < 16; ++i) v[i].a = imageLoad(DepthCur, min(to + ivec2(i & 7, (q + i) >> 3), last)).r;
                [[unroll]] for (int i = 0; i < 16; ++i) {
                    const float l = dot(v[i].rgb, Y), w = max(1.0 - abs(l - me) / apart, 0.0);
                    sum += w * vec4(v[i].rgb + (me - l), v[i].a); count += w;
                }
            }
""")
# ---- 4. adim
arasi("void read_level(texture2D L, int l) {","vec4 level_at(int j) {","""void read_levels() {   // (one place for both passes an invocation: a group waits for all of them once)
    const int li = int(gl_LocalInvocationIndex);
    if (li >= 169) return;
    const int l = li < 100 ? 1 : li < 136 ? 2 : li < 152 ? 3 : li < 161 ? 4 : li < 165 ? 5 : 6, n = kLevelWide[l - 1], k = li - kLevelFrom[l - 1];
    uvec2 w = pc.size;
    [[unroll]] for (int i = 0; i < 6; ++i) if (i < l) w = (w + 1u) / 2u;
    const ivec2 c = clamp(level_first(l) + ivec2(k % n, k / n), ivec2(0), ivec2(w) - 1), e = c + ivec2(int(w.x), 0);
    vec4 a, b;
    if (l == 1) { a = texelFetch(L1, c, 0); b = texelFetch(L1, e, 0); }
    else if (l == 2) { a = texelFetch(L2, c, 0); b = texelFetch(L2, e, 0); }
    else if (l == 3) { a = texelFetch(L3, c, 0); b = texelFetch(L3, e, 0); }
    else if (l == 4) { a = texelFetch(L4, c, 0); b = texelFetch(L4, e, 0); }
    else if (l == 5) { a = texelFetch(L5, c, 0); b = texelFetch(L5, e, 0); }
    else { a = texelFetch(L6, c, 0); b = texelFetch(L6, e, 0); }
    s_mem[2 * li] = packHalf2x16(a.rg); s_mem[2 * li + 1] = packHalf2x16(a.ba);
    s_mem[338 + 2 * li] = packHalf2x16(b.rg); s_mem[339 + 2 * li] = packHalf2x16(b.ba);
}
""")
d("""    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0;
    if (holes) read_levels();
""","""    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0;
    if (holes) { g_trust = imageLoad(Trust, min(ip, ivec2(pc.size) - 1)).r; read_levels(); }
""")
d("""void body(uvec2 px);
void fill_group(ivec2 ip, bool live) {
""","""void body(uvec2 px);
float g_trust;   // (the pixel's, read with the levels)
void fill_group(ivec2 ip, bool live) {
""")
d("""        const float trust = imageLoad(Trust, ip).r;
        if (trust >= 1.0) return;   // (all used: mode 0's input and increments stand)
        const bool bil = (pc.flags & 67108864u) != 0u;
#ifdef LEMMY_SADE
        vec3 fill[2];
""","""#ifdef LEMMY_SADE
        const float trust = g_trust;
#else
        const float trust = imageLoad(Trust, ip).r;
#endif
        if (trust >= 1.0) return;   // (all used: mode 0's input and increments stand)
        const bool bil = (pc.flags & 67108864u) != 0u;
#ifdef LEMMY_SADE
        const vec4 frame = imageLoad(Proxy, ip), stood[2] = vec4[2](imageLoad(D0, ip), imageLoad(D1, ip));
        vec3 fill[2];
""")
d("""        const bool keep = (pc.flags & 268435456u) != 0u;
        vec3 z = keep ? imageLoad(Proxy, ip).rgb : imageLoad(Base, ip).rgb;
        for (uint i = 0u; i < pc.n; ++i) {
#ifdef LEMMY_SADE
            const vec4 old = i == 0u ? imageLoad(D0, ip) : imageLoad(D1, ip);
""","""        const bool keep = (pc.flags & 268435456u) != 0u;
#ifdef LEMMY_SADE
        vec3 z = frame.rgb;
        if (!keep) z = imageLoad(Base, ip).rgb;
#else
        vec3 z = keep ? imageLoad(Proxy, ip).rgb : imageLoad(Base, ip).rgb;
#endif
        for (uint i = 0u; i < pc.n; ++i) {
#ifdef LEMMY_SADE
            const vec4 old = stood[i & 1u];
""")
d("""vec4(clamp(z, 0.0, 1.0), imageLoad(Proxy, ip).a));   // (the first pass's holds no increment)""","""vec4(clamp(z, 0.0, 1.0), frame.a));   // (the first pass's holds no increment)""")
# ---- 6. adim
d("""            for (uint q = 0u; q < 4u; ++q) {
                const uvec2 t = 2u * c + uvec2(q & 1u, q >> 1);
                if (all(lessThan(t, four))) v += texelFetch(L4, ivec2(t.x + i * four.x, t.y), 0);
            }
""","""            vec4 e[4];
            [[unroll]] for (uint q = 0u; q < 4u; ++q) { const uvec2 t = min(2u * c + uvec2(q & 1u, q >> 1), four - 1u); e[q] = texelFetch(L4, ivec2(t.x + i * four.x, t.y), 0); }
            [[unroll]] for (uint q = 0u; q < 4u; ++q) if (all(lessThan(2u * c + uvec2(q & 1u, q >> 1), four))) v += e[q];
""")
open(R+'h31b.comp','w',encoding='utf-8').write(s)
print('2., 4., 6. adim tamam')
