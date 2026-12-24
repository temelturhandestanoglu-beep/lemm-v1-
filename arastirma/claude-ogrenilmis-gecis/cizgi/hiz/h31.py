"""h31: h30'un okumalari toplu (goruntu ve ag girdisi bit bit ayni kalmali)"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h30.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
def arasi(bas,son,yeni):
    """bas'tan son'a kadar (son haric) olan bolumu degistirir"""
    global s
    assert s.count(bas)==1,(s.count(bas),bas[:90]); i=s.index(bas); j=s.index(son,i); s=s[:i]+yeni+s[j:]

# ---------------------------------------------------------------- 1. adim: ilk okumalar tek seferde
arasi("void read_usable(texture2D L, uint l) {","float usable_around(uint l, vec2 p) {","""float alpha_there(texture2D L, uint l, ivec2 k) {
    uvec2 w = pc.size;
    for (uint i = 0u; i < l; ++i) w = (w + 1u) / 2u;
    return texelFetch(L, clamp(alpha_first(l) + k, ivec2(0), ivec2(w) - 1) + ivec2(int((1u - pc.slot) * w.x), 0), 0).a;
}
""")
d("""void read_told() {
    const int b = int(gl_LocalInvocationIndex), n = beside_way();
    if (b >= n * n) return;
    const ivec2 at = known_from() + ivec2(b % n, b / n);
    s_told[b] = all(greaterThanEqual(at, ivec2(0))) && all(lessThan(at, blocks())) ? imageLoad(StableCur, at) : vec4(0.0);
}
""","""// (what a group reads first: these, and how far the stored increments are usable around it; 16 invocations, asked for at once)
void read_first() {
    const ivec2 k = ivec2(gl_LocalInvocationID.xy), k3 = min(k, ivec2(2));
    if (any(greaterThanEqual(k, ivec2(4)))) return;
    const int b = 4 * k.y + k.x, n = beside_way();
    const ivec2 at = known_from() + ivec2(b % n, b / n);
    const float a3 = alpha_there(L3, 3u, k), a4 = alpha_there(L4, 4u, k3), a6 = alpha_there(L6, 6u, k3);
    const vec4 told = imageLoad(StableCur, clamp(at, ivec2(0), blocks() - 1));
    if (b < n * n) s_told[b] = all(greaterThanEqual(at, ivec2(0))) && all(lessThan(at, blocks())) ? told : vec4(0.0);
    s_usable[alpha_from(3u) + 4 * k.y + k.x] = a3;
    if (a3 < 1.0) atomicOr(s_flag[0], 1u);   // (not all of the group is)
    if (k != k3) return;
    s_usable[alpha_from(4u) + 3 * k.y + k.x] = a4; s_usable[alpha_from(6u) + 3 * k.y + k.x] = a6;
    if (a4 < 1.0) atomicOr(s_flag[1], 1u);   // (nor all of it and 16 pixels around: the levels are cut, never rounded up to 1)
}
""")
# ---------------------------------------------------------------- 1. adim: grubun yerleri, cizgiler ve pikselin kendisi tek seferde
arasi("""// The nine places of all the pixels of a group lie in its own 16 lines""","""// Where the nine places of this pixel lie there (kAround).""","""// The nine places of all the pixels of a group lie in its own 16 lines from 9 pixels before it to 9 after it (34 wide), in the 4 lines
// above and below those from 4 before to 4 after (24 wide), and in the 5 lines beyond as wide as the group: 896 pixels, read once for
// the group (seven words each: this frame's measurement and the trust, this pass's old increment and how lately uncovered, the
// picture, the other pass's increment). An invocation asks for all it reads - its three or four of these, the lines of the blocks
// around (read_known's part) and its own pixel - before it uses any of it, so that a group waits for the memory once.
vec4 g_raw;      // the pixel's own answer; the input it was made from (the second pass's); its vector
vec3 g_into;
vec2 g_moves;
uint line_at(int y);
ivec2 outer_place(uint m) {   // (the m-th of the 384 pixels outside of the group's own 16 lines of 32)
    if (m < 160u) return ivec2(int(m & 15u), int(m >> 4) + (m < 80u ? -9 : 15));
    if (m < 352u) { const uint v = (m - 160u) / 24u; return ivec2(int(m - 160u - 24u * v) - 4, int(v) + (v < 4u ? -4 : 12)); }
    return ivec2(23 + int(m & 1u), int((m - 352u) >> 1));
}
void keep_place(ivec2 t, vec3 colour, vec3 answer, vec3 into, float trust, vec4 a, vec4 b) {
    const ivec2 c = clamp(ivec2(gl_WorkGroupID.xy * 16u) + t, ivec2(0), ivec2(pc.size) - 1);
    const uint at = 7u * uint(int(line_at(t.y)) + t.x);
    const vec4 now = vec4(answer - into, trust), was = pc.slot == 0u ? b : a;
    vec4 own = pc.slot == 0u ? a : b;
    if (was.a > own.a) own.a = joined_late(own.a, was.a, usable_around(6u, vec2(c) + 0.5));
    s_mem[at] = packHalf2x16(now.rg); s_mem[at + 1u] = packHalf2x16(now.ba); s_mem[at + 2u] = packHalf2x16(own.rg); s_mem[at + 3u] = packHalf2x16(own.ba);
    s_mem[at + 4u] = packHalf2x16(colour.rg); s_mem[at + 5u] = packHalf2x16(vec2(colour.b, was.r)); s_mem[at + 6u] = packHalf2x16(was.gb);
}
void find_known(out ivec2 from[3], out bvec3 has);
void keep_known(int q, vec4 v);
void read_group(ivec2 ip) {
    const ivec2 l = ivec2(gl_LocalInvocationID.xy), first = ivec2(gl_WorkGroupID.xy * 16u), last = ivec2(pc.size) - 1;
    const uint li = gl_LocalInvocationIndex;
    const bool second = pc.slot != 0u, sure = s_flag[1] == 0u, four = li < 128u;
    const ivec2 t[4] = ivec2[4](l - ivec2(9, 0), l + ivec2(7, 0), outer_place(li), outer_place(li + 256u));
    const ivec2 c0 = clamp(first + t[0], ivec2(0), last), c1 = clamp(first + t[1], ivec2(0), last), c2 = clamp(first + t[2], ivec2(0), last), c3 = clamp(first + t[3], ivec2(0), last);
    ivec2 from[3]; bvec3 has;
    find_known(from, has);
    const uvec2 mt = pc.mbase + min(uvec2((vec2(ip) + 0.5) * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u);
    vec3 e[4] = vec3[4](vec3(0.0), vec3(0.0), vec3(0.0), vec3(0.0)), n[4] = e, z[4] = e;   // the picture, the answer, the input
    vec4 a[4] = vec4[4](vec4(0.0), vec4(0.0), vec4(0.0), vec4(0.0)), b[4] = a, k[3] = vec4[3](vec4(0.0), vec4(0.0), vec4(0.0));
    vec4 w = vec4(1.0);
    e[0] = imageLoad(Proxy, c0).rgb; e[1] = imageLoad(Proxy, c1).rgb; e[2] = imageLoad(Proxy, c2).rgb;
    n[0] = imageLoad(Raw, c0).rgb; n[1] = imageLoad(Raw, c1).rgb; n[2] = imageLoad(Raw, c2).rgb;
    a[0] = imageLoad(D0, c0); a[1] = imageLoad(D0, c1); a[2] = imageLoad(D0, c2);
    b[0] = imageLoad(D1, c0); b[1] = imageLoad(D1, c1); b[2] = imageLoad(D1, c2);
    g_raw = imageLoad(Raw, ip); g_moves = texelFetch(Motion, ivec2(mt), 0).xy;
    if (second) { z[0] = imageLoad(Put, c0).rgb; z[1] = imageLoad(Put, c1).rgb; z[2] = imageLoad(Put, c2).rgb; g_into = imageLoad(Put, ip).rgb; }
    if (!sure) { w.x = imageLoad(Trust, c0).r; w.y = imageLoad(Trust, c1).r; w.z = imageLoad(Trust, c2).r; }
    if (four) {
        e[3] = imageLoad(Proxy, c3).rgb; n[3] = imageLoad(Raw, c3).rgb; a[3] = imageLoad(D0, c3); b[3] = imageLoad(D1, c3);
        if (second) z[3] = imageLoad(Put, c3).rgb;
        if (!sure) w.w = imageLoad(Trust, c3).r;
    }
    if (has.x) k[0] = imageLoad(D3, from[0]);
    if (has.y) k[1] = imageLoad(D3, from[1]);
    if (has.z) k[2] = imageLoad(D3, from[2]);
    [[unroll]] for (int i = 0; i < 4; ++i)
        if (i < 3 || four) keep_place(t[i], e[i], n[i], second ? z[i] : clamp(e[i], 0.0, 1.0), sure ? 1.0 : clamp(w[i], 0.0, 1.0), a[i], b[i]);
    if (has.x) keep_known(0, k[0]);
    if (has.y) keep_known(1, k[1]);
    if (has.z) keep_known(2, k[2]);
}
""")
# cizgilerin yeri: donguden cikarildi
arasi("void read_known() {","int g_line = -1;","""// (the lines that fit, one block after the other; 11 texels a line, up to three of them an invocation)
void find_known(out ivec2 from[3], out bvec3 has) {
    from = ivec2[3](ivec2(0), ivec2(0), ivec2(0)); has = bvec3(false);
    if (side() != 16) return;
    const int li = int(gl_LocalInvocationIndex);
    int mine = kLines;
    if (s_told[own_block(min(ivec2(gl_WorkGroupID.xy * 16u), ivec2(pc.size) - 1))].z >= 0.5) {
        const ivec3 j = li + ivec3(0, 256, 512), line = j / 11, t = j - 11 * line;
        int total = 0;
        [[unroll]] for (int i = 0; i < 9; ++i) {
            const int b = int((i < 8 ? 0x62075314u : 0x8u) >> (4 * (i & 7))) & 15, lines = int(s_told[b].z) + 1;
            if (lines < 2 || total + lines > kLines) continue;
            if (li == b) mine = total;
            const ivec2 to = 16 * (known_from() + ivec2(b % 3, b / 3));
            [[unroll]] for (int q = 0; q < 3; ++q)
                if (line[q] >= total && line[q] < total + lines) { from[q] = to + ivec2(t[q], line[q] - total); has[q] = true; }
            total += lines;
        }
    }
    if (li < 9) s_line[li] = uint(mine);
}
void keep_known(int q, vec4 v) {
    const uint j = gl_LocalInvocationIndex + 256u * uint(q);
    s_mem[kKnown + 2u * j] = packHalf2x16(v.rg); s_mem[kKnown + 2u * j + 1u] = packHalf2x16(v.ba);
}
""")
d("""    if (joins) { read_told(); read_usable(L3, 3u); read_usable(L4, 4u); read_usable(L6, 6u); }
    barrier();
    if (joins) { read_around(); read_known(); }
    barrier();
""","""    if (joins) read_first();
    barrier();
    if (joins) read_group(min(ivec2(px), ivec2(pc.size) - 1));
    barrier();
""")
# pikselin kendisi: grubun bellegindekiler ve onceden istenenler
d("""        const bool apart = (pc.flags & kSplit) != 0u;
        const vec4 a = apart ? imageLoad(Raw, ip) : imageLoad(Answer, ip), b = imageLoad(Proxy, ip);
        const vec3 fresh = a.rgb - (!apart ? imageLoad(Base, ip).rgb : pc.slot == 0u ? clamp(b.rgb, 0.0, 1.0) : imageLoad(Put, ip).rgb);
""","""        const bool apart = (pc.flags & kSplit) != 0u, grouped = in_group();
        vec4 a, b;
        vec3 into, stored = vec3(0.0);   // (the slot's input; the other pass's increment)
        if (grouped) {
            a = g_raw; b = vec4(0.0);   // (its alpha has no use here)
            find_around();
            seen_at(g_place[0], b.rgb, stored);
            into = pc.slot == 0u ? clamp(b.rgb, 0.0, 1.0) : g_into;
        } else {
            a = apart ? imageLoad(Raw, ip) : imageLoad(Answer, ip); b = imageLoad(Proxy, ip);
            into = !apart ? imageLoad(Base, ip).rgb : pc.slot == 0u ? clamp(b.rgb, 0.0, 1.0) : imageLoad(Put, ip).rgb;
        }
        const vec3 fresh = a.rgb - into;
""")
d("""            const vec4 value=i==pc.slot?vec4(fresh,0):ld4(i,ip);
""","""#ifdef LEMMY_SADE
            const vec4 value = i == pc.slot ? vec4(fresh, 0.0) : grouped ? vec4(stored, 0.0) : ld4(i, ip);
#else
            const vec4 value=i==pc.slot?vec4(fresh,0):ld4(i,ip);
#endif
""")
# hareket ve gecen karenin bes yeri
d("""    const uvec2 mt = pc.mbase + min(uvec2(p * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u);
    const float speed = length(texelFetch(Motion, ivec2(mt), 0).xy * pc.mscale);
    const bool slow = speed < 0.75;
""","""    const float speed = length(g_moves * pc.mscale);
    const bool slow = speed < 0.75;
    vec3 before[5];   // (last frame's picture at the five nearest)
    if (slow) [[unroll]] for (int k = 0; k < 5; ++k) before[k] = texelFetch(BasePrev, clamp(ip + kAround[k], ivec2(0), last), 0).rgb;
""")
d("if (slow && k < 5) { const vec3 e = abs(colour - texelFetch(BasePrev, clamp(ip + kAround[k], ivec2(0), last), 0).rgb); change","if (slow && k < 5) { const vec3 e = abs(colour - before[k]); change",2)
d('''    const vec2 p = vec2(px) + 0.5;
    find_around();
''','''    const vec2 p = vec2(px) + 0.5;   // (find_around has run: the group's reads)
''')
# halkalar (2. adim, kucuk resimde 1. adim)
arasi("""    for (int k = 0; k < 16; ++k) {
        const ivec2 c = clamp(ip + kRing[k], ivec2(0), last);""","""    const float each = 1.0 / max(sum, 1e-6);""","""    float sure[16];
    [[unroll]] for (int k = 0; k < 16; ++k) sure[k] = clamp(imageLoad(Trust, clamp(ip + kRing[k], ivec2(0), last)).r, 0.0, 1.0);
    [[unroll]] for (int k = 0; k < 16; k += 4) {   // (four at a time asked for together)
        vec3 e[4], a[4], z[4], o[4];
        [[unroll]] for (int i = 0; i < 4; ++i)
            if (sure[k + i] >= 0.5) {
                const ivec2 c = clamp(ip + kRing[k + i], ivec2(0), last);
                e[i] = imageLoad(Proxy, c).rgb; a[i] = imageLoad(Raw, c).rgb;
                if (pc.slot == 0u) o[i] = imageLoad(D1, c).rgb; else { o[i] = imageLoad(D0, c).rgb; z[i] = imageLoad(Put, c).rgb; }
            }
        [[unroll]] for (int i = 0; i < 4; ++i) {
            const float trust = sure[k + i];
            if (trust < 0.5) continue;
            const vec3 colour = e[i], n = a[i] - (pc.slot == 0u ? clamp(colour, 0.0, 1.0) : z[i]), d = colour - here, was = o[i];
            const float t = 0.6 * exp(-dot(d, d) / 0.0016) * trust * trust;
            m += t * was; f += t * n; mf += t * dot(was, n); ff += t * dot(n, n); sum += t;
        }
    }
""")
open(R+'h31a.comp','w',encoding='utf-8').write(s)
print('1. adim tamam')
