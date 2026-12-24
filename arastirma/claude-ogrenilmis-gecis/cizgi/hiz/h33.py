"""h33: h32 + hesabin kendisi kisaldi (goruntu ve ag girdisi bit bit ayni kalmali)"""
import sys
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h32.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
def arasi(bas,son,yeni):
    global s
    assert s.count(bas)==1,(s.count(bas),bas[:90]); i=s.index(bas); j=s.index(son,i); s=s[:i]+yeni+s[j:]
K=set(sys.argv[1:]) if len(sys.argv)>1 else set('ABCDEF')
# A: grup bellegi adresleri 24 bitlik carpmayla (araligi derleyiciye soyler)
if 'A' in K:
    d("    const uint at = 7u * uint(int(line_at(t.y)) + t.x);\n","    const uint at = 7u * (uint(int(line_at(t.y)) + t.x) & 1023u);   // (the masks here and below change nothing: they tell the compiler that a short multiplication will do)\n")
    d("uint line_at(int y) { return y >= 0 && y < 16 ? 34u * uint(y) + 9u : 548u + 24u * uint(y < 0 ? y + 9 : y - 7); }","uint line_at(int y) { return y >= 0 && y < 16 ? 34u * (uint(y) & 15u) + 9u : 548u + 24u * (uint(y < 0 ? y + 9 : y - 7) & 31u); }")
    d("vec3 box_base(ivec2 at) { const uint i = kMoved + 6u * uint(kBox * at.y + at.x);","uint box_at(ivec2 at) { return kMoved + 6u * (uint(kBox * (at.y & 31) + (at.x & 31)) & 1023u); }\nvec3 box_base(ivec2 at) { const uint i = box_at(at);")
    d("vec4 box_slot(uint i, ivec2 at) { const uint k = kMoved + 6u * uint(kBox * at.y + at.x) + 2u + 2u * i;","vec4 box_slot(uint i, ivec2 at) { const uint k = box_at(at) + 2u + 2u * (i & 1u);")
    d("float box_late(ivec2 at) { return unpackHalf2x16(s_mem[kMoved + 6u * uint(kBox * at.y + at.x) + 3u + 2u * (1u - pc.slot)]).y; }","float box_late(ivec2 at) { return unpackHalf2x16(s_mem[box_at(at) + 3u + 2u * (1u - (pc.slot & 1u))]).y; }")
    d("    const int y = (k * kOver[l - 1]) >> 16, x = k - kLevelWide[l - 1] * y;","    const int y = ((k & 127) * (kOver[l - 1] & 0xFFFF)) >> 16, x = k - (kLevelWide[l - 1] & 15) * (y & 15);")
# B: piramit: her katin yerleri ilk 64 islemciye (geri kalan dalgalar atlar)
if 'B' in K:
    arasi("vec4 pyr_get(uint i, uint li) {","void pyramid_first(uvec2 px, bool live) {","""// (in s_mem: places 0 to 255 are the pixels, for both passes; then levels 1 to 3, 64, 16 and 4 places each)
const uint kPyrFrom[4] = uint[4](0u, 2560u, 3072u, 3200u), kPyrHas[4] = uint[4](256u, 64u, 16u, 4u);
vec4 pyr_get(uint l, uint i, uint li) { const uint a = kPyrFrom[l] + 4u * (kPyrHas[l] * i + li); return vec4(uintBitsToFloat(s_mem[a]), uintBitsToFloat(s_mem[a + 1u]), uintBitsToFloat(s_mem[a + 2u]), uintBitsToFloat(s_mem[a + 3u])); }
void pyr_put(uint l, uint i, uint li, vec4 v) { const uint a = kPyrFrom[l] + 4u * (kPyrHas[l] * i + li); [[unroll]] for (uint k = 0u; k < 4u; ++k) s_mem[a + k] = floatBitsToUint(v[k]); }
// The mean of the four places of level l, of this size, under one of the next: `c` the first of them, `li` where it lies among the group's, `wide` of them a line.
vec4 pyr_four(uint l, uint i, uint li, uint wide, uvec2 c, uvec2 size) {
    vec4 s = pyr_get(l, i, li);   // (in pyr1's order)
    if (c.x + 1u < size.x) s += pyr_get(l, i, li + 1u);
    if (c.y + 1u < size.y) { s += pyr_get(l, i, li + wide); if (c.x + 1u < size.x) s += pyr_get(l, i, li + wide + 1u); }
    return as_stored(s * 0.25);
}
""")
    d("    const uvec2 l = gl_LocalInvocationID.xy;\n    const uint li = gl_LocalInvocationIndex, near = 2048u;\n","    const uint li = gl_LocalInvocationIndex, near = 2048u;\n")
    d("    pyr_put(0u, li, live ? vec4(g_moved[0].rgb * w, w) : vec4(0.0)); pyr_put(1u, li, live ? vec4(g_moved[1].rgb * w, w) : vec4(0.0));","    pyr_put(0u, 0u, li, live ? vec4(g_moved[0].rgb * w, w) : vec4(0.0)); pyr_put(0u, 1u, li, live ? vec4(g_moved[1].rgb * w, w) : vec4(0.0));")
    arasi("    uvec2 size = pc.size;   // (the level's before)\n","// Step 6, for 16 x 16 places of level 5 a group.","""    // (a level's places are the work of the group's first invocations, 64, 16, 4 and 1 of them: the others are done)
    uvec2 size = pc.size;   // (the level's before)
    [[unroll]] for (uint k = 1u; k <= 4u; ++k) {
        const uint wide = 16u >> k, before = 2u * wide;   // (the group's places a line: of this level, of the one before)
        const uvec2 to = uvec2(li & (wide - 1u), li >> (4u - k)), c = gl_WorkGroupID.xy * before + 2u * to;
        if (li < wide * wide && all(lessThan(c, size))) {
            [[unroll]] for (uint i = 0u; i < 2u; ++i) {
                const vec4 v = pyr_four(k - 1u, i, 2u * (before * to.y + to.x), before, c, size);
                const ivec2 at = ivec2((c.x >> 1) + i * ((size.x + 1u) / 2u), c.y >> 1);
                if (k == 1u) imageStore(L1Out, at, v); else if (k == 2u) imageStore(L2Out, at, v); else if (k == 3u) imageStore(L3Out, at, v); else imageStore(L4Out, at, v);
                if (k < 4u) pyr_put(k, i, li, v);
            }
            if (depth && k == 1u) {
                vec2 dn = vec2(0.0);
                for (uint q = 0u; q < 4u; ++q) {
                    if (((q & 1u) != 0u && c.x + 1u >= pc.size.x) || (q > 1u && c.y + 1u >= pc.size.y)) continue;
                    const uint at = near + 2u * (16u * (2u * to.y + (q >> 1)) + 2u * to.x + (q & 1u));
                    dn += vec2(uintBitsToFloat(s_mem[at]), uintBitsToFloat(s_mem[at + 1u]));
                }
                imageStore(DP1Out, ivec2(c) / 2, vec4(dn * 0.25, 0.0, 0.0));
            }
        }
        if (k < 4u) barrier();
        size = (size + 1u) / 2u;
    }
}
""")
    d("        pyr_put(i, li, v);\n    }\n    barrier();\n    if (all(lessThan(c, five)) && all(equal(l & 1u, uvec2(0u))))\n        for (uint i = 0u; i < 2u; ++i) imageStore(L6Out, ivec2((c.x >> 1) + i * six.x, c.y >> 1), pyr_four(i, li, 1u, c, five));","        pyr_put(0u, i, li, v);\n    }\n    barrier();\n    if (all(lessThan(c, five)) && all(equal(l & 1u, uvec2(0u))))\n        for (uint i = 0u; i < 2u; ++i) imageStore(L6Out, ivec2((c.x >> 1) + i * six.x, c.y >> 1), pyr_four(0u, i, li, 16u, c, five));")
# C: kutunun ilk yeri bir kez
if 'C' in K:
    d("bool g_wrong;                   // (the vector is not one)","bool g_wrong;                   // (the vector is not one)\nivec2 g_box;                    // (where the group's box begins)")
    d("const ivec2 i0 = ivec2(b0), at = i0 - box_first();","const ivec2 i0 = ivec2(b0), at = i0 - g_box;")
    d("end = ivec2(pc.size) - 1, k = at - box_first();","end = ivec2(pc.size) - 1, k = at - g_box;")
    d("last = ivec2(pc.size) - 1, k0 = i0 - box_first();","last = ivec2(pc.size) - 1, k0 = i0 - g_box;")
    d("    const ivec2 first = box_first(), last = ivec2(pc.size) - 1;\n","    const ivec2 first = box_first(), last = ivec2(pc.size) - 1;\n    g_box = first;\n")
# D: bos baslangic degerleri yok
if 'D' in K:
    d("""    vec3 e[4] = vec3[4](vec3(0.0), vec3(0.0), vec3(0.0), vec3(0.0)), n[4] = e, z[4] = e;   // the picture, the answer, the input
    vec4 a[4] = vec4[4](vec4(0.0), vec4(0.0), vec4(0.0), vec4(0.0)), b[4] = a, k[3] = vec4[3](vec4(0.0), vec4(0.0), vec4(0.0));
    vec4 w = vec4(1.0);
""","""    vec3 e[4], n[4], z[4];   // the picture, the answer, the input (what is not read is not used)
    vec4 a[4], b[4], k[3], w;
""")
# E: cizgiler: bir islemci bir cizginin uc degerini okur
if 'E' in K:
    arasi("// (the lines that fit, one block after the other;","int g_line = -1;","""// (the lines that fit, one block after the other; 11 texels a line: four invocations a line, three texels each, the last one two)
void find_known(out ivec2 from[3], out bvec3 has) {
    from = ivec2[3](ivec2(0), ivec2(0), ivec2(0)); has = bvec3(false);
    if (side() != 16) return;
    const int li = int(gl_LocalInvocationIndex), line = li >> 2, part = 3 * (li & 3);
    int mine = kLines;
    if (s_told[own_block(min(ivec2(gl_WorkGroupID.xy * 16u), ivec2(pc.size) - 1))].z >= 0.5) {
        int total = 0, which = -1, first = 0;   // (the block whose line this is, and its first one)
        [[unroll]] for (int i = 0; i < 9; ++i) {
            const int b = int((i < 8 ? 0x62075314u : 0x8u) >> (4 * (i & 7))) & 15, lines = int(s_told[b].z) + 1;
            const bool fits = lines >= 2 && total + lines <= kLines;
            if (fits && li == b) mine = total;
            if (fits && line >= total) { which = b; first = total; }
            total += fits ? lines : 0;
        }
        if (line < total) {
            const ivec2 to = 16 * (known_from() + ivec2(which % 3, which / 3)) + ivec2(part, line - first);
            from = ivec2[3](to, to + ivec2(1, 0), to + ivec2(2, 0)); has = bvec3(true, true, part != 9);
        }
    }
    if (li < 9) s_line[li] = uint(mine);
}
void keep_known(int q, vec4 v) {
    const uint li = gl_LocalInvocationIndex, at = kKnown + kEach * (li >> 2) + 6u * (li & 3u) + 2u * uint(q);
    s_mem[at] = packHalf2x16(v.rg); s_mem[at + 1u] = packHalf2x16(v.ba);
}
""")
    d("""    if (has.x) k[0] = imageLoad(D3, from[0]);
    if (has.y) k[1] = imageLoad(D3, from[1]);
    if (has.z) k[2] = imageLoad(D3, from[2]);
""","""    if (has.x) { k[0] = imageLoad(D3, from[0]); k[1] = imageLoad(D3, from[1]); if (has.z) k[2] = imageLoad(D3, from[2]); }
""")
    d("""    if (has.x) keep_known(0, k[0]);
    if (has.y) keep_known(1, k[1]);
    if (has.z) keep_known(2, k[2]);
""","""    if (has.x) { keep_known(0, k[0]); keep_known(1, k[1]); if (has.z) keep_known(2, k[2]); }
""")
# F: duvar: bir kez bakilir, dallanmadan toplanir
if 'F' in K:
    arasi("bool known_here(ivec2 ip, vec3 here) {","// Each value counts by what it was worked out from","""void look_up(ivec2 ip, vec3 here) {
    g_line = s_told[own_block(ip)].z < 0.5 ? 0 : 1;
    if (g_line == 0) return;
    const float me = dot(here, vec3(.2126, .7152, .0722));
    const vec2 f = (vec2(ip) + 0.5) / float(side()) - 0.5, t = fract(f);
    float sum = 0.0;
    [[unroll]] for (int k = 0; k < 4; ++k) {
        const ivec2 o = ivec2(k & 1, k >> 1), block = clamp(ivec2(floor(f)) + o, ivec2(0), blocks() - 1), at = block - known_from();
        const int b = beside_way() * at.y + at.x;
        const vec4 told = s_told[b];
        const bool has = side() == 16 ? s_line[b] < uint(kLines) : told.z >= 0.5;   // (a block that has no line counts for nothing: the first one there is stands for it)
        const float u = clamp((me - told.x) * told.y, 0.0, told.z), i = min(floor(u), told.z - 1.0), up = u - i;
        g_from[k] = side() == 16 ? ivec3(int(kKnown + kEach * (has ? (s_line[b] + uint(i)) & 63u : 0u)), 0, 0) : ivec3(side() * block, int(max(i, 0.0)));
        g_part[k] = vec2(0.0);
        if (side() != 16 && !has) continue;
        const vec3 gap = mix(told_by(k, 0, 8).rgb, told_by(k, 1, 8).rgb, up) - here;
        const vec2 near = mix(1.0 - t, t, vec2(o));
        const float w = has ? near.x * near.y * (exp(-dot(gap, gap) / 0.0016) + 0.02) : 0.0;
        g_part[k] = w * vec2(1.0 - up, up); sum += w;
    }
    [[unroll]] for (int k = 0; k < 4; ++k) g_part[k] /= max(sum, 1e-6);
}
bool known_here(ivec2 ip, vec3 here) {
    if (g_line < 0) look_up(ip, here);
    return g_line > 0;
}
""")
    d("""    for (int k = 0; k < 4; ++k) {
        if (g_part[k].x + g_part[k].y < 0.002) continue;
        for (int l = 0; l < 2; ++l) {
            const float w = g_part[k][l];
""","""    [[unroll]] for (int k = 0; k < 4; ++k) {
        const bool counts = g_part[k].x + g_part[k].y >= 0.002;
        if (side() != 16 && !counts) continue;   // (there a line is read from the pictures)
        [[unroll]] for (int l = 0; l < 2; ++l) {
            const float w = counts ? g_part[k][l] : 0.0;
""")
open(R+('h33'+''.join(sorted(K)) if len(sys.argv)>1 else R and 'h33')+'.comp','w',encoding='utf-8').write(s)
# G: kutudan okurken adres bir kez, geri kalani sabit uzaklik
if not sys.argv[1:] or 'G' in K:
    s=open(R+'h33.comp',encoding='utf-8').read()
    d("vec3 box_base(ivec2 at) { const uint i = box_at(at);","vec3 box_base(uint i) {")
    d("vec4 box_slot(uint i, ivec2 at) { const uint k = box_at(at) + 2u + 2u * (i & 1u);","vec4 box_slot(uint k) {")
    d("float box_late(ivec2 at) { return unpackHalf2x16(s_mem[box_at(at) + 3u + 2u * (1u - (pc.slot & 1u))]).y; }","float box_late(uint k) { return unpackHalf2x16(s_mem[k + 3u + 2u * (1u - (pc.slot & 1u))]).y; }")
    d("uint box_at(ivec2 at) {","// (a place's first word; the next one is 6 words on, the next line's kLine)\nconst uint kLine = 6u * uint(kBox);\nuint box_at(ivec2 at) {")
    d("    if (in_box(at, 2)) return mix(mix(box_slot(i, at), box_slot(i, at + ivec2(1, 0)), w.x), mix(box_slot(i, at + ivec2(0, 1)), box_slot(i, at + ivec2(1, 1)), w.x), w.y);\n",
      "    if (in_box(at, 2)) { const uint k = box_at(at) + 2u + 2u * (i & 1u); return mix(mix(box_slot(k), box_slot(k + 6u), w.x), mix(box_slot(k + kLine), box_slot(k + kLine + 6u), w.x), w.y); }\n")
    d("    const float had = in_box(k - 2, 5) ? max(box_late(k), max(box_late(k + 2), box_late(k - 2)))\n","    const uint first = box_at(k - 2);\n    const float had = in_box(k - 2, 5) ? max(box_late(first + 2u * (kLine + 6u)), max(box_late(first + 4u * (kLine + 6u)), box_late(first)))\n")
    d("    if (in_box(k0, 4)) { [[unroll]] for (int k = 0; k < 16; ++k) near[k] = box_base(k0 + ivec2(k & 3, k >> 2)); }\n","    if (in_box(k0, 4)) { const uint first = box_at(k0); [[unroll]] for (uint k = 0u; k < 16u; ++k) near[k] = box_base(first + 6u * (k & 3u) + kLine * (k >> 2)); }\n")
    open(R+'h33.comp','w',encoding='utf-8').write(s)
# H: duvara bir yerde, bir kez bakilir
if not sys.argv[1:] or 'H' in K:
    s=open(R+'h33.comp',encoding='utf-8').read()
    d("""bool known_here(ivec2 ip, vec3 here) {
    if (g_line < 0) look_up(ip, here);
    return g_line > 0;
}
""","")
    d("int g_line = -1;   // (-1: not looked up yet)\n","")
    d("bool known_here(ivec2 ip, vec3 here);\n","void look_up(ivec2 ip, vec3 here);\nint g_line = 0;   // (1: look_up found the pixel's own block among step 2's)\n",1)
    d("    if (used < 0.98 && area > 0.3 && known_here(ip, here)) {","    if (used < 0.98 && area > 0.3 && g_line > 0) {")
    d("        if (pc.n == 2u && g_new > 0.0 && !known_here(ip, b.rgb)) g_new = 0.0;","        if (pc.n == 2u && g_new > 0.0 && g_line == 0) g_new = 0.0;")
    d("            seen_at(g_place[0], b.rgb, stored);\n","            seen_at(g_place[0], b.rgb, stored);\n            look_up(ip, b.rgb);\n")
    open(R+'h33.comp','w',encoding='utf-8').write(s)
# I: kutudaki pikseller icin hesap yarim degerlerle dogrudan; disina cikanlarinki ayri
if not sys.argv[1:] or 'I' in K:
    s=open(R+'h33.comp',encoding='utf-8').read()
    d("""    vec3 near[16], above[3];
    if (in_box(k0, 4)) { const uint first = box_at(k0); [[unroll]] for (uint k = 0u; k < 16u; ++k) near[k] = box_base(first + 6u * (k & 3u) + kLine * (k >> 2)); }
    else { [[unroll]] for (int k = 0; k < 16; ++k) near[k] = texelFetch(BasePrev, clamp(i0 + ivec2(k & 3, k >> 2), ivec2(0), last), 0).rgb; }
    [[unroll]] for (int y = 0; y < 4; ++y) {
        const vec3 a = near[4 * y], b = near[4 * y + 1], c = near[4 * y + 2], d = near[4 * y + 3];
        const vec3 row[3] = vec3[3](mix(a, b, wx.x), mix(b, c, wx.y), mix(c, d, wx.z));
        if (y > 0)
            for (int x = 0; x < 3; ++x) {
                const vec3 pm = mix(above[x], row[x], wy[y - 1]);
                em += dot(pm, lw);
                if (x == 1 && y == 2) pq = pm;
            }
        above = row;
    }
}
""","""    vec3 near[16];
    if (in_box(k0, 4)) {
        const uint first = box_at(k0);
        [[unroll]] for (uint k = 0u; k < 16u; ++k) near[k] = box_base(first + 6u * (k & 3u) + kLine * (k >> 2));
        nine_moved(near, wx, wy, em, pq);
    } else {
        [[unroll]] for (int k = 0; k < 16; ++k) near[k] = texelFetch(BasePrev, clamp(i0 + ivec2(k & 3, k >> 2), ivec2(0), last), 0).rgb;
        nine_moved(near, wx, wy, em, pq);
    }
}
""")
    d("void around(ivec2 ip, vec2 q,","""// Nine bilinear samples one pixel apart, of 4 x 4 pixels: the sum of their brightness, and the one in the middle.
void nine_moved(vec3 near[16], vec3 wx, vec3 wy, out float em, out vec3 pq) {
    const vec3 lw = vec3(0.2126, 0.7152, 0.0722);
    vec3 above[3];
    em = 0.0;
    [[unroll]] for (int y = 0; y < 4; ++y) {
        const vec3 a = near[4 * y], b = near[4 * y + 1], c = near[4 * y + 2], d = near[4 * y + 3];
        const vec3 row[3] = vec3[3](mix(a, b, wx.x), mix(b, c, wx.y), mix(c, d, wx.z));
        if (y > 0)
            [[unroll]] for (int x = 0; x < 3; ++x) {
                const vec3 pm = mix(above[x], row[x], wy[y - 1]);
                em += dot(pm, lw);
                if (x == 1 && y == 2) pq = pm;
            }
        above = row;
    }
}
void around(ivec2 ip, vec2 q,""")
    d("uint line_at(int y) { return y >= 0 && y < 16 ? 34u * (uint(y) & 15u) + 9u : 548u + 24u * (uint(y < 0 ? y + 9 : y - 7) & 31u); }","uint line_at(int y) { return mix(548u + 24u * (uint(mix(y - 7, y + 9, y < 0)) & 31u), 34u * (uint(y) & 15u) + 9u, y >= 0 && y < 16); }")
    open(R+'h33.comp','w',encoding='utf-8').write(s)
