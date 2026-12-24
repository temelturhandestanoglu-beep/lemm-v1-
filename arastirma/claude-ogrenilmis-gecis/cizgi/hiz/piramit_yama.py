"""piramit_yama.py KAYNAK(h15) CIKTI(h16) : 0. adim piramidin ilk dort katini birden yapar (bir grup = 4. katin bir yeri), son iki kat tek kucuk adimda (6)"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
def arasi(bas,son,yeni):
    global s
    assert s.count(bas)==1 and s.count(son)>=1,(s.count(bas),s.count(son),bas[:60]); i=s.index(bas); j=s.index(son,i); s=s[:i]+yeni+s[j:]
d('// (steps 0, 2 and 4 are always specialised)','// (steps 0, 2, 4 and 6 are always specialised)')
d('const uint kMem = kStep == 2u ? 5402u : kStep == 0u ? 6060u : kStep == 4u ? 676u : kStep == 1u ? 7152u : 1u;\n',
  'const uint kMem = kStep == 2u ? 5402u : kStep == 0u ? 4524u : kStep == 4u ? 676u : kStep == 1u ? 7152u : kStep == 6u ? 2048u : 1u;\n')
d('const uint kMoved = 1620u, kScratch = 4524u;\n','const uint kMoved = 1620u;\n')
arasi("// Step 0's end, pyr1's own: the fill's pyramid's first level.\n",'void around(ivec2 ip, vec2 q,','''// The fill's pyramid, both passes at once: levels 1 to 4 at the end of step 0 (a group is one place of the fourth), 5 and 6 in
// step 6. Each place is a quarter of the sum of four places of the level before, as they are stored: pyr1's and il_pp.comp's values.
#define L2Out D2
#define L3Out D3
#define L4Out D7
#define L5Out D2
#define L6Out D3
// (cut to a half, as a picture of halves takes it: a level is made from what the picture of the one before holds)
vec4 as_stored(vec4 v) {
    return mix(uintBitsToFloat(floatBitsToUint(v) & 0xFFFFE000u), trunc(v * 16777216.0) / 16777216.0, lessThan(abs(v), vec4(6.103515625e-5)));
}
vec4 pyr_get(uint i, uint li) { const uint a = 4u * (256u * i + li); return vec4(uintBitsToFloat(s_mem[a]), uintBitsToFloat(s_mem[a + 1u]), uintBitsToFloat(s_mem[a + 2u]), uintBitsToFloat(s_mem[a + 3u])); }
void pyr_put(uint i, uint li, vec4 v) { const uint a = 4u * (256u * i + li); for (uint k = 0u; k < 4u; ++k) s_mem[a + k] = floatBitsToUint(v[k]); }
// The mean of the four places of a level of this size under one of the next, `c` the first of them, `gap` invocations of the group apart.
vec4 pyr_four(uint i, uint li, uint gap, uvec2 c, uvec2 size) {
    vec4 s = pyr_get(i, li);   // (in pyr1's order)
    if (c.x + 1u < size.x) s += pyr_get(i, li + gap);
    if (c.y + 1u < size.y) { s += pyr_get(i, li + 16u * gap); if (c.x + 1u < size.x) s += pyr_get(i, li + 17u * gap); }
    return as_stored(s * 0.25);
}
void pyramid_first(uvec2 px, bool live) {
    const ivec2 ip = ivec2(px);
    const uvec2 l = gl_LocalInvocationID.xy;
    const uint li = gl_LocalInvocationIndex, near = 2048u;
    const bool depth = (pc.flags & 1073741824u) != 0u;
    const float w = live ? imageLoad(Trust, ip).r : 0.0;
    const vec4 mine[2] = vec4[2](live ? vec4(imageLoad(D0, ip).rgb * w, w) : vec4(0.0), live ? vec4(imageLoad(D1, ip).rgb * w, w) : vec4(0.0));
    barrier();   // (from here on s_mem holds the pyramid)
    pyr_put(0u, li, mine[0]); pyr_put(1u, li, mine[1]);
    if (depth) { const vec2 z = live ? vec2(imageLoad(DepthCur, ip).r * w, w) : vec2(0.0); s_mem[near + 2u * li] = floatBitsToUint(z.x); s_mem[near + 2u * li + 1u] = floatBitsToUint(z.y); }
    barrier();
    uvec2 size = pc.size;   // (the level's before)
    for (uint k = 1u; k <= 4u; ++k) {
        const uint gap = 1u << (k - 1u), wide = (size.x + 1u) / 2u;
        if (live && all(equal(l & (2u * gap - 1u), uvec2(0u)))) {
            const uvec2 c = px >> (k - 1u);
            for (uint i = 0u; i < 2u; ++i) {
                const vec4 v = pyr_four(i, li, gap, c, size);
                const ivec2 to = ivec2((c.x >> 1) + i * wide, c.y >> 1);
                if (k == 1u) imageStore(L1Out, to, v); else if (k == 2u) imageStore(L2Out, to, v); else if (k == 3u) imageStore(L3Out, to, v); else imageStore(L4Out, to, v);
                pyr_put(i, li, v);
            }
            if (depth && k == 1u) {
                vec2 dn = vec2(0.0);
                for (uint q = 0u; q < 4u; ++q) {
                    if (((q & 1u) != 0u && px.x + 1u >= pc.size.x) || (q > 1u && px.y + 1u >= pc.size.y)) continue;
                    const uint at = near + 2u * (li + (q & 1u) + 16u * (q >> 1));
                    dn += vec2(uintBitsToFloat(s_mem[at]), uintBitsToFloat(s_mem[at + 1u]));
                }
                imageStore(DP1Out, ip / 2, vec4(dn * 0.25, 0.0, 0.0));
            }
        }
        barrier();
        size = (size + 1u) / 2u;
    }
}
// Step 6, for 16 x 16 places of level 5 a group.
void pyramid_last() {
    const uvec2 c = gl_GlobalInvocationID.xy, l = gl_LocalInvocationID.xy;
    const uint li = gl_LocalInvocationIndex;
    uvec2 four = pc.size;
    for (int k = 0; k < 4; ++k) four = (four + 1u) / 2u;
    const uvec2 five = (four + 1u) / 2u, six = (five + 1u) / 2u;
    for (uint i = 0u; i < 2u; ++i) {
        vec4 v = vec4(0.0);
        if (all(lessThan(c, five))) {
            for (uint q = 0u; q < 4u; ++q) {
                const uvec2 t = 2u * c + uvec2(q & 1u, q >> 1);
                if (all(lessThan(t, four))) v += texelFetch(L4, ivec2(t.x + i * four.x, t.y), 0);
            }
            v = as_stored(v * 0.25);
            imageStore(L5Out, ivec2(c.x + i * five.x, c.y), v);
        }
        pyr_put(i, li, v);
    }
    barrier();
    if (all(lessThan(c, five)) && all(equal(l & 1u, uvec2(0u))))
        for (uint i = 0u; i < 2u; ++i) imageStore(L6Out, ivec2((c.x >> 1) + i * six.x, c.y >> 1), pyr_four(i, li, 1u, c, five));
}
''')
d('    if (kStep == 2u) { work_out(); return; }\n','    if (kStep == 2u) { work_out(); return; }\n    if (kStep == 6u) { pyramid_last(); return; }\n')
open(sys.argv[2],'w',encoding='utf-8').write(s)
