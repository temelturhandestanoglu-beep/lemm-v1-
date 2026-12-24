"""h31c: 0. adimin okumalari da toplu"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h31b.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
def arasi(bas,son,yeni):
    global s
    assert s.count(bas)==1,(s.count(bas),bas[:90]); i=s.index(bas); j=s.index(son,i); s=s[:i]+yeni+s[j:]
# 4. adim: bolme yerine carpma
d("""    const int l = li < 100 ? 1 : li < 136 ? 2 : li < 152 ? 3 : li < 161 ? 4 : li < 165 ? 5 : 6, n = kLevelWide[l - 1], k = li - kLevelFrom[l - 1];
""","""    const int l = li < 100 ? 1 : li < 136 ? 2 : li < 152 ? 3 : li < 161 ? 4 : li < 165 ? 5 : 6, k = li - kLevelFrom[l - 1];
    const int y = (k * kOver[l - 1]) >> 16, x = k - kLevelWide[l - 1] * y;   // (k over the level's width, and the rest)
""")
d("clamp(level_first(l) + ivec2(k % n, k / n), ivec2(0), ivec2(w) - 1)","clamp(level_first(l) + ivec2(x, y), ivec2(0), ivec2(w) - 1)")
d("const int kLevelWide[6] = int[6](10, 6, 4, 3, 2, 2), kLevelFrom[6] = int[6](0, 100, 136, 152, 161, 165);","const int kLevelWide[6] = int[6](10, 6, 4, 3, 2, 2), kLevelFrom[6] = int[6](0, 100, 136, 152, 161, 165), kOver[6] = int[6](6554, 10923, 16384, 21846, 32768, 32768);")
# ---- 0. adim: grubun cevresi ve pikselin kendisi
arasi("vec2 vector_at(uvec2 px) {","ivec2 box_first() {","""// What a pixel reads at its own place in step 0, asked for together with what its group reads: the frame, last frame's picture there, both
// increments, its vector; then, once that is known, where it leads from and the vector there.
vec4 g_cur, g_stood[2];
vec3 g_prev;
vec2 g_move, g_source, g_there;   // (the vector as given; the place it leads from; the vector given there)
bool g_wrong;                   // (the vector is not one)
float g_deep[9];                // (the depth around, for the nearest of nine)
uvec2 moves_at(vec2 p) { return pc.mbase + min(uvec2(p * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u); }
float deep_at(uvec2 mt) { return texelFetch(DepthIn, ivec2(pc.dbase + min((mt - pc.mbase) * pc.dgrid / pc.mgrid, pc.dgrid - 1u)), 0).r; }
ivec2 beside(uvec2 t, int k) { return clamp(ivec2(t) + ivec2(k % 3 - 1, k / 3 - 1), ivec2(pc.mbase), ivec2(pc.mbase + pc.mgrid) - 1); }
""")
arasi("void read_box() {","bool in_box(ivec2 at, int n) {","""void keep_box(uint j, vec3 base, vec4 s0, vec4 s1) {
    const uint at = kMoved + 6u * j;
    s_mem[at] = packHalf2x16(base.rg); s_mem[at + 1u] = packHalf2x16(vec2(base.b, 0.0));
    s_mem[at + 2u] = packHalf2x16(s0.rg); s_mem[at + 3u] = packHalf2x16(s0.ba); s_mem[at + 4u] = packHalf2x16(s1.rg); s_mem[at + 5u] = packHalf2x16(s1.ba);
}
void read_box(ivec2 ip) {
    const ivec2 first = box_first(), last = ivec2(pc.size) - 1;
    const uint li = gl_LocalInvocationIndex, lj = li + 256u;
    const bool two = lj < uint(kBox * kBox);
    const ivec2 c = clamp(first + ivec2(li % uint(kBox), li / uint(kBox)), ivec2(0), last), e = clamp(first + ivec2(lj % uint(kBox), lj / uint(kBox)), ivec2(0), last);
    vec3 b0 = texelFetch(BasePrev, c, 0).rgb, b1 = vec3(0.0);
    vec4 s0 = texelFetch(S0, c, 0), s1 = texelFetch(S1, c, 0), t0 = vec4(0.0), t1 = vec4(0.0);
    if (two) { b1 = texelFetch(BasePrev, e, 0).rgb; t0 = texelFetch(S0, e, 0); t1 = texelFetch(S1, e, 0); }
    const vec2 p = vec2(ip) + 0.5;
    vec2 given = g_move;
    // vector dilation (flags & 256, FSR2/3): the vector of the nearest of the 3 x 3 motion texels, so an object's
    // edge moves with the object, not with what is behind it
    if ((pc.flags & 256u) != 0u) {
        const uvec2 t = moves_at(p);
        uvec2 best = t; float bn = nearness_of(g_deep[4]);
        [[unroll]] for (int k = 0; k < 9; ++k) { const float nn = nearness_of(g_deep[k]); if (nn > bn) { bn = nn; best = uvec2(beside(t, k)); } }
        given = texelFetch(Motion, ivec2(best), 0).xy;
    }
    const vec2 mv = given * pc.mscale;
    // A bad guide must never be cast to a texture coordinate. Mark this pixel uncovered.
    g_wrong = !valid_move(mv);
    g_source = p + (g_wrong ? -2.0 * vec2(pc.size) : mv);
    g_there = texelFetch(Motion, ivec2(moves_at(clamp(g_source, vec2(0.0), vec2(pc.size) - 0.001))), 0).xy;
    keep_box(li, b0, s0, s1);
    if (two) keep_box(lj, b1, t0, t1);
}
""")
arasi("void look_around() {","// The fill's pyramid, both passes at once","""void keep_around(uint j, vec3 cb, vec3 pm) {
    const vec3 lw = vec3(0.2126, 0.7152, 0.0722);
    s_mem[4u * j] = floatBitsToUint(cb.r); s_mem[4u * j + 1u] = floatBitsToUint(cb.g); s_mem[4u * j + 2u] = floatBitsToUint(cb.b); s_mem[4u * j + 3u] = floatBitsToUint(dot(cb, lw));
    s_mem[1296u + j] = floatBitsToUint(dot(pm, lw));
}
void look_around(ivec2 ip) {
    const bool keep = (pc.flags & 268435456u) != 0u, moves = (pc.flags & 1u) != 0u;
    const uint li = gl_LocalInvocationIndex, lj = li + 256u;
    const bool two = moves && lj < 324u;
    const ivec2 first = ivec2(gl_WorkGroupID.xy * 16u) - 1, last = ivec2(pc.size) - 1;
    const ivec2 c = clamp(first + ivec2(li % 18u, li / 18u), ivec2(0), last), e = clamp(first + ivec2(lj % 18u, lj / 18u), ivec2(0), last);
    const uvec2 mt = moves_at(vec2(ip) + 0.5);
    vec3 a0 = vec3(0.0), a1 = a0, p0 = a0, p1 = a0;
    if (keep) { g_cur = imageLoad(Proxy, ip); if (moves) a0 = imageLoad(Proxy, c).rgb; if (two) a1 = imageLoad(Proxy, e).rgb; }
    else { g_cur = imageLoad(Base, ip); if (moves) a0 = imageLoad(Base, c).rgb; if (two) a1 = imageLoad(Base, e).rgb; }
    g_stood[0] = texelFetch(S0, ip, 0); g_stood[1] = texelFetch(S1, ip, 0); g_prev = texelFetch(BasePrev, ip, 0).rgb;
    g_move = vec2(0.0);
    if (!moves) return;
    p0 = texelFetch(BasePrev, c, 0).rgb; g_move = texelFetch(Motion, ivec2(mt), 0).xy;
    if (two) p1 = texelFetch(BasePrev, e, 0).rgb;
    if ((pc.flags & 256u) != 0u) [[unroll]] for (int k = 0; k < 9; ++k) g_deep[k] = deep_at(uvec2(beside(mt, k)));
    keep_around(li, a0, p0);
    if (two) keep_around(lj, a1, p1);
    const uvec2 l = gl_LocalInvocationID.xy, k = (l - 2u) / 11u;
    if (all(equal(l, 2u + 11u * k))) { const vec2 mv = g_move * pc.mscale; s_box[2u * k.y + k.x] = ivec2(floor(valid_move(mv) ? mv : vec2(0.0))); }
}
""")
d("""        if ((pc.flags & 1u) != 0u) { look_around(); find_box(); barrier(); read_box(); }
        barrier();
""","""        const ivec2 own = min(ivec2(px), ivec2(pc.size) - 1);
        look_around(own);
        if ((pc.flags & 1u) != 0u) { barrier(); read_box(own); }
        barrier();
""")
# yakinlik: okuma ve cevirme ayri
d("""// (cut to a half, as a picture of halves takes it)""","""float nearness_of(float d) { return d >= 0.0 && d <= 1.0 ? ((pc.flags & 1024u) != 0u ? d : 1.0 - d) : 0.0; }   // (near_at's, of a depth already read)
// (cut to a half, as a picture of halves takes it)""")
# ---- govde
d("""        const vec4 b = keep ? imageLoad(Proxy, ip) : imageLoad(Base, ip);
        if ((pc.flags & 2u) != 0u) {
            vec3 h = texelFetch(BasePrev, ip, 0).rgb;
""","""#ifdef LEMMY_SADE
        const vec4 b = g_cur;
#define PREV_HERE g_prev
#define STOOD(i) g_stood[(i) & 1u]
#else
        const vec4 b = keep ? imageLoad(Proxy, ip) : imageLoad(Base, ip);
#define PREV_HERE texelFetch(BasePrev, ip, 0).rgb
#define STOOD(i) src(i, ip)
#endif
        if ((pc.flags & 2u) != 0u) {
            vec3 h = PREV_HERE;
""")
d("h = post(i, h, h + src(i, ip).rgb);","h = post(i, h, h + STOOD(i).rgb);")
d("if (pc.slot < pc.n) h += src(pc.slot, ip).rgb;","if (pc.slot < pc.n) h += STOOD(pc.slot).rgb;")
d("const float prior_lead=src((pc.slot+pc.n-1u)%pc.n,ip).a;","const float prior_lead=STOOD((pc.slot+pc.n-1u)%pc.n).a;")
d("""        if ((pc.flags & 1u) != 0u) {
            uvec2 t = pc.mbase + min(uvec2((vec2(px) + 0.5) * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u);
""","""#ifdef LEMMY_SADE
        if ((pc.flags & 1u) != 0u) {
            invalid_move = g_wrong; q = g_source;
            inside = all(greaterThanEqual(q, vec2(0.0))) && all(lessThanEqual(q, vec2(pc.size)));
        }
#else
        if ((pc.flags & 1u) != 0u) {
            uvec2 t = pc.mbase + min(uvec2((vec2(px) + 0.5) * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u);
""")
d("""            inside = all(greaterThanEqual(q, vec2(0.0))) && all(lessThanEqual(q, vec2(pc.size)));
        }
        // Overlays that do not move""","""            inside = all(greaterThanEqual(q, vec2(0.0))) && all(lessThanEqual(q, vec2(pc.size)));
        }
#endif
        // Overlays that do not move""")
d("vec3 err = abs(b.rgb - mix(pq, texelFetch(BasePrev, ip, 0).rgb, stay));","vec3 err = abs(b.rgb - mix(pq, PREV_HERE, stay));")
d("const vec3 pv = mix(pq, texelFetch(BasePrev, ip, 0).rgb, stay), o","const vec3 pv = mix(pq, PREV_HERE, stay), o")
d("""                const vec2 vq = vprev ? mvprev(q) : texelFetch(Motion, ivec2(t2), 0).xy * pc.mscale;
""","""#ifdef LEMMY_SADE
                const vec2 vq = vprev ? mvprev(q) : g_there * pc.mscale;
#else
                const vec2 vq = vprev ? mvprev(q) : texelFetch(Motion, ivec2(t2), 0).xy * pc.mscale;
#endif
""")
# iki egim birlikte okunur
d("""                    const vec2 gp = grad_v(tc, v);
                    const float cmax = 0.5 * lv;
""","""#ifdef LEMMY_SADE
                    const bool both = (pc.flags & 1048576u) != 0u;
                    vec2 here[4], there[4] = vec2[4](vec2(0.0), vec2(0.0), vec2(0.0), vec2(0.0));
                    slopes_at(tc, here);
                    if (both) slopes_at(ivec2(t2), there);
                    const vec2 gp = slope_of(here, v);
#else
                    const vec2 gp = grad_v(tc, v);
#endif
                    const float cmax = 0.5 * lv;
""")
d("""                        const vec2 gq = grad_v(ivec2(t2), v);
""","""#ifdef LEMMY_SADE
                        const vec2 gq = slope_of(there, v);
#else
                        const vec2 gq = grad_v(ivec2(t2), v);
#endif
""")
d("""vec2 mvprev(vec2 p) {   // last frame's vector""","""#ifdef LEMMY_SADE
void slopes_at(ivec2 c, out vec2 m[4]) {   // (grad_v in two parts: what it reads, what it makes of it)
    const ivec2 lo = ivec2(pc.mbase), hi = ivec2(pc.mbase + pc.mgrid) - 1;
    m[0] = texelFetch(Motion, clamp(c + ivec2(2, 0), lo, hi), 0).xy; m[1] = texelFetch(Motion, clamp(c - ivec2(2, 0), lo, hi), 0).xy;
    m[2] = texelFetch(Motion, clamp(c + ivec2(0, 2), lo, hi), 0).xy; m[3] = texelFetch(Motion, clamp(c - ivec2(0, 2), lo, hi), 0).xy;
}
vec2 slope_of(vec2 m[4], vec2 d) {
    const vec2 step = 2.0 * vec2(pc.size) / vec2(pc.mgrid);
    const vec2 mx = (m[0] - m[1]) * pc.mscale / (2.0 * step.x), my = (m[2] - m[3]) * pc.mscale / (2.0 * step.y);
    const vec2 gradient = mx * d.x + my * d.y;
    return all(lessThanEqual(abs(gradient), vec2(1e15))) ? gradient : vec2(0.0);
}
#else
#endif
vec2 mvprev(vec2 p) {   // last frame's vector""")
# around: yerinde duran piksel; kutunun disina cikanlar toplu
d("if (all(equal(q, vec2(ip) + 0.5))) { em = es; pq = texelFetch(BasePrev, ip, 0).rgb; return; }","if (all(equal(q, vec2(ip) + 0.5))) { em = es; pq = g_prev; return; }")
d("""    const bool near_by = in_box(k0, 4);
    vec3 above[3];
    for (int y = 0; y < 4; ++y) {
        vec3 a, b, c, d;
        if (near_by) { a = box_base(k0 + ivec2(0, y)); b = box_base(k0 + ivec2(1, y)); c = box_base(k0 + ivec2(2, y)); d = box_base(k0 + ivec2(3, y)); }
        else {
            a = texelFetch(BasePrev, clamp(i0 + ivec2(0, y), ivec2(0), last), 0).rgb; b = texelFetch(BasePrev, clamp(i0 + ivec2(1, y), ivec2(0), last), 0).rgb;
            c = texelFetch(BasePrev, clamp(i0 + ivec2(2, y), ivec2(0), last), 0).rgb; d = texelFetch(BasePrev, clamp(i0 + ivec2(3, y), ivec2(0), last), 0).rgb;
        }
""","""    vec3 near[16], above[3];
    if (in_box(k0, 4)) { [[unroll]] for (int k = 0; k < 16; ++k) near[k] = box_base(k0 + ivec2(k & 3, k >> 2)); }
    else { [[unroll]] for (int k = 0; k < 16; ++k) near[k] = texelFetch(BasePrev, clamp(i0 + ivec2(k & 3, k >> 2), ivec2(0), last), 0).rgb; }
    [[unroll]] for (int y = 0; y < 4; ++y) {
        const vec3 a = near[4 * y], b = near[4 * y + 1], c = near[4 * y + 2], d = near[4 * y + 3];
""")
# iki artim: yerinde
d("else cached = src(pc.slot, ip).rgb; }","else cached = STOOD(pc.slot).rgb; }")
d("""        if((pc.flags&1u)==0u)g_prev_alpha=src(pc.slot,ip).a;
        if(stay>0) {cached=mix(cached,src(pc.slot,ip).rgb,stay);g_prev_alpha=mix(g_prev_alpha,src(pc.slot,ip).a,stay);}
""","""        if((pc.flags&1u)==0u)g_prev_alpha=STOOD(pc.slot).a;
        if(stay>0) {cached=mix(cached,STOOD(pc.slot).rgb,stay);g_prev_alpha=mix(g_prev_alpha,STOOD(pc.slot).a,stay);}
""")
d("(pc.flags & 1u) != 0u ? moved_slot(i, q).rgb : src(i, ip).rgb;","(pc.flags & 1u) != 0u ? moved_slot(i, q).rgb : STOOD(i).rgb;")
d("if(stay>0 && i!=pc.slot)v=mix(v,src(i,ip).rgb,stay);","if(stay>0 && i!=pc.slot)v=mix(v,STOOD(i).rgb,stay);")
# ne kadar once acildi: vektor zaten okundu
d("""    const vec2 p = vec2(ip) + 0.5;
    const uvec2 mt = pc.mbase + min(uvec2(p * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u);
    const vec2 q = p + texelFetch(Motion, ivec2(mt), 0).xy * pc.mscale;
    if (!(all""","""    const vec2 p = vec2(ip) + 0.5, q = p + g_move * pc.mscale;
    if (!(all""")
open(R+'h31c.comp','w',encoding='utf-8').write(s)
print('0. adim tamam')
