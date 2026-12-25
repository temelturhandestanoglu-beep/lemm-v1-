"""v2.py CIKTI [esik=a,b] [even=a,b] [fark=a,b] : kapanan secenek. Urunun kurali, ama yalniz cevresinde NR'nin tek bir sey yaptigi yerde; baska her yerde ag, yayimlanan Sade'nin gecmisini bit bit alir.
fark: gecen kare orada gorulen, bu pikselden a..b koddan az farkliysa hic sorulmaz (kart yuku).
adim 0: sorulan pikselde yayimlanan gecmis yazilir, degisiklik alfada bekler; 8x8 blokta dort pikselden biri cevresine bakar (24 yer, gecen karenin artislari). adim 6: 128x128 bolgelerin toplami. adim 4: cevredeki bolgelerin payi esigi gecerse degisir."""
import sys
S='/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast/il.comp'; t=open(S,encoding='utf8').read(); A=dict(a.split('=') for a in sys.argv[2:])
e0,e1=map(float,A.get('esik','0.5,0.65').split(',')); v0,v1=map(float,A.get('even','2,3').split(','))
def r(a,b,n=1):
    global t
    assert t.count(a)==n,(t.count(a),a[:120]); t=t.replace(a,b)
# --- adim 0
r("""            float still = 0.0, keeps = 1.0;
            if ((looks < 1.0 || stay > 0.0) && inside && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                still = stay; keeps = smoothstep(0.5, 1.0, looks);
            }
            if (still > 0.0) had = mix(had, had_here(), still);
            if (pc.slot != 0u && (pc.flags & 2048u) != 0u) {   // (the first pass's grade; of one sample, bilinear)
                const vec3 from = mix(pq, g_prev, still), plain = from + mix(w, g_stood[0].rgb, still);
                had += post(0u, from, plain) - plain;
            }
            imageStore(Hist, ip, vec4(clamp(had, 0.0, 1.0), keeps));
""","""            float keeps = 1.0;
            if ((looks < 1.0 || stay > 0.0) && inside && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                keeps = smoothstep(0.5, 1.0, looks) + 2.0 * floor(7.0 * stay + 0.5);
                if (((ip.x | ip.y) & 1) == 0) {
                    const uint k = 4u + 2u * (gl_LocalInvocationID.y >> 3) + (gl_LocalInvocationID.x >> 3);
                    atomicAdd(s_flag[k], 16u); atomicAdd(s_flag[k + 4u], uint(16.0 * even(ip, q - vec2(ip) - 0.5) + 0.5));
                }
            }
            if (pc.slot != 0u && (pc.flags & 2048u) != 0u) {   // (the first pass's grade; of one sample, bilinear)
                const vec3 plain = pq + w;
                had += post(0u, pq, plain) - plain;
            }
            imageStore(Hist, ip, vec4(clamp(had, 0.0, 1.0), keeps));
""")
r("""// Nine bilinear samples one pixel apart, of 4 x 4 pixels: the sum of their brightness, and the one in the middle.""","""#ifdef LEMMY_SADE_GHOST
// Has NR done one and the same to what lies around, on the surface that moves by v? Last frame's increments, 24 places of what was seen then.
float even(ivec2 ip, vec2 v) {
    vec3 all = vec3(0.0);   // (how many, their change, its square)
    for (int k = 0; k < 24; ++k) {
        const ivec2 c = ip + (k < 16 ? kRing[k] : 2 * kRing[k - 8]), from = ivec2(floor(vec2(c) + 0.5 + v));
        if (any(lessThan(min(c, from), ivec2(0))) || any(greaterThanEqual(max(c, from), ivec2(pc.size)))) continue;
        if (distance(goes(vec2(c) + 0.5), v) >= 1.0 + 0.05 * length(v)) continue;   // (it moves otherwise: another thing)
        const vec3 now = (pc.flags & 268435456u) != 0u ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb, off = abs(now - texelFetch(BasePrev, from, 0).rgb);
        if (max(off.r, max(off.g, off.b)) > 0.12) continue;   // (hidden a frame ago as well)
        const float d = dot(texelFetch(S0, from, 0).rgb + texelFetch(S1, from, 0).rgb, vec3(0.2126, 0.7152, 0.0722));
        all += (k < 16 ? 1.0 : 0.5) * vec3(1.0, d, d * d);
    }
    if (all.x < 2.0) return 0.0;
    const float mean = all.y / all.x;
    return 1.0 - smoothstep(V0, V1, sqrt(max(all.z / all.x - mean * mean, 0.0)));
}
#endif
// Nine bilinear samples one pixel apart, of 4 x 4 pixels: the sum of their brightness, and the one in the middle.""".replace('V0','%.6f'%(v0/255)).replace('V1','%.6f'%(v1/255)))
r("""        if (li < 4u) s_flag[li] = 0u;
        const ivec2 own = min(ivec2(px), ivec2(pc.size) - 1);""","""        if (li < 12u) s_flag[li] = 0u;
        const ivec2 own = min(ivec2(px), ivec2(pc.size) - 1);""")
r("""imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, 0.0, 0.0, float(s_flag[li])));""","""imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, float(s_flag[8u + li]) / 16.0, float(s_flag[4u + li]) / 16.0, float(s_flag[li])));""")
# --- adim 6
r("""    if (kStep == 6u) { pyramid_last(); return; }
""","""    if (kStep == 6u) { pyramid_last(); even_last(); return; }
""")
r("""void fill_group(ivec2 ip, bool live) {
    // (a group is one place of level 4, whose alpha is 1 only where all of its increments are used: the levels are cut, never rounded up)
    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0;
""","""// Of the pixels asked in each 128 x 128, how many and how many of them lie among even ones: the sums, left at its first block's place.
void even_last() {
    const uint li = gl_LocalInvocationIndex;
    const ivec2 row = (ivec2(pc.size) + 7) / 8, l = ivec2(gl_LocalInvocationID.xy), first = 64 * ivec2(gl_WorkGroupID.xy);
    barrier();
    if (li < 32u) s_flag[li] = 0u;
    barrier();
    vec2 n = vec2(0.0);
    for (int k = 0; k < 16; ++k) {
        const ivec2 at = first + 4 * l + ivec2(k & 3, k >> 2);
        if (all(lessThan(at, row))) n += imageLoad(StableCur, at + ivec2(row.x, 0)).gb;
    }
    const uint one = uint(l.y >> 2) * 4u + uint(l.x >> 2);
    atomicAdd(s_flag[one], uint(16.0 * n.x + 0.5)); atomicAdd(s_flag[16u + one], uint(16.0 * n.y + 0.5));
    barrier();
    const ivec2 at = first + 16 * ivec2(li & 3u, li >> 2);
    if (li < 16u && all(lessThan(at, row)))
        imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, float(s_flag[li]) / 16.0, float(s_flag[16u + li]) / 16.0, imageLoad(StableCur, at + ivec2(row.x, 0)).a));
}
// The share of even ones in the regions around a pixel, each the less the farther it lies: no edge anywhere.
float even_here(ivec2 ip) {
    const ivec2 row = (ivec2(pc.size) + 7) / 8, many = (row + 15) / 16;
    const vec2 at = (vec2(ip) + 0.5) / 128.0 - 0.5;
    vec2 n = vec2(0.0);
    for (int k = 0; k < 16; ++k) {
        const ivec2 r = ivec2(floor(at)) - 1 + ivec2(k & 3, k >> 2);
        if (any(lessThan(r, ivec2(0))) || any(greaterThanEqual(r, many))) continue;
        const vec2 d = max(1.0 - 0.5 * abs(vec2(r) - at), vec2(0.0));
        n += d.x * d.y * imageLoad(StableCur, 16 * r + ivec2(row.x, 0)).gb;
    }
    return smoothstep(E0, E1, n.x / max(n.y, 1e-3));
}
void fill_group(ivec2 ip, bool live) {
    // (a group is one place of level 4, whose alpha is 1 only where all of its increments are used: the levels are cut, never rounded up)
    // (or something of it was asked for the network's history)
    const uint li = gl_LocalInvocationIndex;
    if (li < 4u) {
        const ivec2 row = (ivec2(pc.size) + 7) / 8, at = 2 * ivec2(gl_WorkGroupID.xy) + ivec2(li & 1u, li >> 1);
        s_flag[li] = all(lessThan(at, row)) && imageLoad(StableCur, at + ivec2(row.x, 0)).b > 0.0 ? 1u : 0u;
    }
    barrier();
    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0 || (s_flag[0] | s_flag[1] | s_flag[2] | s_flag[3]) != 0u;
""".replace('E0','%.4f'%e0).replace('E1','%.4f'%e1))
# --- adim 4
r("""        if (trust >= 1.0) return;   // (all used: mode 0's input and increments stand)
""","""        vec4 had = imageLoad(Hist, ip);
        if (trust >= 1.0 && had.a == 1.0) return;   // (all used: mode 0's input and increments stand)
""")
r("""        const vec4 had = imageLoad(Hist, ip);
        if (had.a < 1.0) {   // (just uncovered""","""        if (had.a != 1.0) {   // (asked: what was in place last frame, as far as it fits, and the rest from around - where all around is even)
            const float share = even_here(ip), still = floor(0.5 * had.a) / 7.0, keeps = had.a - 2.0 * floor(0.5 * had.a);
            if (share > 0.0 && still > 0.0) {
                const vec3 base = texelFetch(BasePrev, ip, 0).rgb, one = texelFetch(S0, ip, 0).rgb;
                vec3 was = had_of(base, one, texelFetch(S1, ip, 0).rgb);
                if (pc.slot != 0u && (pc.flags & 2048u) != 0u) was += post(0u, base, base + one) - base - one;
                had.rgb = mix(had.rgb, clamp(was, 0.0, 1.0), still * share);
            }
            had.a = 1.0 - share * (1.0 - keeps);
            if (had.a == 1.0) imageStore(Hist, ip, had);
        }
        if (trust >= 1.0 && had.a == 1.0) return;
        if (had.a < 1.0) {   // (just uncovered""")
r("""            if (i == 0u) imageStore(D0, ip, vec4(v, old.a)); else imageStore(D1, ip, vec4(v, old.a));
""","""            if (trust < 1.0) { if (i == 0u) imageStore(D0, ip, vec4(v, old.a)); else imageStore(D1, ip, vec4(v, old.a)); }
""")
r("""        if (pc.slot != 0u) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), frame.a));   // (the first pass's holds no increment)
""","""        if (pc.slot != 0u && trust < 1.0) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), frame.a));   // (the first pass's holds no increment)
""")
if 'fark' in A:
    f0,f1=map(float,A['fark'].split(','))
    r("""            if ((looks < 1.0 || stay > 0.0) && inside && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                keeps = smoothstep(0.5, 1.0, looks) + 2.0 * floor(7.0 * stay + 0.5);
""","""            // (what was seen there hardly differs from this: nothing to leave behind, and nothing to ask)
            const vec3 lw = vec3(0.2126, 0.7152, 0.0722), unlike = pq - b.rgb, off = abs(vec3((was - own) / 9.0) + unlike - dot(unlike, lw));
            const float far = smoothstep(F0, F1, max(off.r, max(off.g, off.b)));
            if ((looks < 1.0 || stay > 0.0) && inside && far > 0.0 && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                keeps = 1.0 - far * (1.0 - smoothstep(0.5, 1.0, looks)) + 2.0 * floor(7.0 * far * stay + 0.5);
""".replace('F0','%.6f'%(f0/255)).replace('F1','%.6f'%(f1/255)))
open(sys.argv[1],'w',encoding='utf8').write(t)
