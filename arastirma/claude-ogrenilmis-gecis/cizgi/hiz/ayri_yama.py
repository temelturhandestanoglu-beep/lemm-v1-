"""ayri_yama.py KAYNAK(h14b) CIKTI(h15) : 7. adim kalkar. Agin girdisi (Put), ham cevabi (Raw) ve bu karenin olcumu (Kept) ayri resimlerde durur;
"ne kadar once acildi" bilgisi 0. adimda (gecen karenin verisi zaten eldeyken) bulunur."""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
def arasi(bas,son,yeni):
    global s
    assert s.count(bas)==1 and s.count(son)>=1,(s.count(bas),s.count(son),bas[:60]); i=s.index(bas); j=s.index(son,i); s=s[:i]+yeni+s[j:]
# basliklar
d('// LEMMY_SADE (renodx_il_sade*.spv, 2.1.17 Sade test): step 1 with the plain display rule, and step 7 before it. The network\'s input,\n',
  '// LEMMY_SADE (renodx_il_sade*.spv, 2.1.17 Sade test): step 1 with the plain display rule, and step 2 before it. The network\'s input,\n')
d('// (steps 0, 4 and 7 are always specialised)','// (steps 0, 2 and 4 are always specialised)')
d('''#ifdef LEMMY_SADE
layout(set = 0, binding = 20, rgba16f) uniform image2D Hist;   // (free once the network has read it: step 7 writes it, step 1 reads it)
#else
layout(set = 0, binding = 20, rgba16f) uniform writeonly image2D Hist;
#endif
''','''layout(set = 0, binding = 20, rgba16f) uniform writeonly image2D Hist;
#ifdef LEMMY_SADE
// In a normal frame of the pair (kSplit) what the shared pair writes over itself stays apart, so that step 1 can read around a pixel
// while it writes: the network's input (Put; Base holds the frame itself from step 0 on), the network's answer as it came (Raw;
// the picture shown goes to Answer) and this frame's measurement (Kept: this slot's increment for the next frame).
#define Put D4
#define Raw D5
#define Kept D6
const uint kSplit = 4096u;
#else
#endif
''')
d('(step 7: for each 8 x 8 block of the group;','(step 0: for each 8 x 8 block of the group;')
# 6. duzey: grubun 9 piksel oncesinden 9 sonrasina
d('shared float s_usable[29];\n','shared float s_usable[34];\n')
d('''// How far the stored increments are usable around p, levels 3, 4 and 6 of the fill's pyramid (lvb's alpha): a group lies between
// 4 x 4, 3 x 3 and 2 x 2 of their places, read once for all of it.
''','''// How far the stored increments are usable around p, levels 3, 4 and 6 of the fill's pyramid (lvb's alpha): a group lies between
// 4 x 4 and 3 x 3 of the first two's places, with 9 pixels around it between 3 x 3 of the last one's, read once for all of it.
''')
d('int alpha_wide(uint l) { return l == 3u ? 4 : l == 4u ? 3 : 2; }\n','int alpha_wide(uint l) { return l == 3u ? 4 : 3; }\n')
d('ivec2 alpha_first(uint l) { return ivec2(floor((vec2(gl_WorkGroupID.xy * 16u) + 0.5) / float(1u << l) - 0.5)); }\n',
  'ivec2 alpha_first(uint l) { return ivec2(floor((vec2(gl_WorkGroupID.xy * 16u) + (l == 6u ? -8.5 : 0.5)) / float(1u << l) - 0.5)); }\n')
# 7. adim yerine
arasi('// How lately this place came out from behind something nearer:','// The share of the pass that was not measured in this frame.','''// How lately this place came out from behind something nearer: 1 in this frame, falling to 0 over six frames, so that it
// draws no border anywhere. By the depth guide: did something nearer stand a frame ago where this place was then? If not,
// what last frame had for the place is taken along with it (the alpha of the slot it measured, Kept), whatever moved: the
// camera, the figure or both. A game without depth: a place counts as uncovered where last frame's increments could not be
// followed though they could around it (a light over all of the picture leaves none around).
// Step 0 finds both parts, where it has last frame's pictures at hand (lately): what the place brings along goes into the
// alpha of this pass's increment, what this frame's tests say into the other pass's. Here the two are joined.
float joined_late(float before, float lost, float usable) { return lost > before ? max(before, lost * smoothstep(0.05, 0.3, usable)) : before; }
vec4 pair_at(uint i, ivec2 c) { return i == 0u ? imageLoad(D0, c) : imageLoad(D1, c); }   // (where only a pair can be)
// This frame's measurement at a place of this colour: the network's answer less its input, which for the first pass is the frame.
vec3 measured(ivec2 c, vec3 colour) { return imageLoad(Raw, c).rgb - (pc.slot == 0u ? clamp(colour, 0.0, 1.0) : imageLoad(Put, c).rgb); }
''')
d('vec3 pair_ld(uint i, ivec2 c) { return i == 0u ? imageLoad(D0, c).rgb : imageLoad(D1, c).rgb; }   // (ld, where only a pair can be)\n','')
d('''    const vec4 now = imageLoad(Hist, c), own = imageLoad(D2, c);
    const vec3 colour = (pc.flags & 268435456u) != 0u ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb, was = pair_ld(1u - pc.slot, c);
''','''    const vec3 colour = imageLoad(Proxy, c).rgb;
    const vec4 now = vec4(measured(c, colour), clamp(imageLoad(Trust, c).r, 0.0, 1.0)), was = pair_at(1u - pc.slot, c);
    vec4 own = pair_at(pc.slot, c);
    if (was.a > own.a) own.a = joined_late(own.a, was.a, usable_around(6u, vec2(c) + 0.5));
''')
# 2. adim
d('''Place place_at(ivec2 c) {
    Place q;
    q.n = imageLoad(Hist, c);
    q.colour = (pc.flags & 268435456u) != 0u ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb;
    q.late = imageLoad(D2, c).a;
    q.was = pair_ld(1u - pc.slot, c);
''','''float usable_there(ivec2 c) {   // (usable_around(6u, ..) for any place)
    uvec2 w = pc.size;
    for (int i = 0; i < 6; ++i) w = (w + 1u) / 2u;
    const vec2 f = (vec2(c) + 0.5) / 64.0 - 0.5, b0 = floor(f), t = f - b0;
    const ivec2 a = clamp(ivec2(b0), ivec2(0), ivec2(w) - 1), b = clamp(ivec2(b0) + 1, ivec2(0), ivec2(w) - 1), from = ivec2(int((1u - pc.slot) * w.x), 0);
    return mix(mix(texelFetch(L6, from + a, 0).a, texelFetch(L6, from + ivec2(b.x, a.y), 0).a, t.x),
               mix(texelFetch(L6, from + ivec2(a.x, b.y), 0).a, texelFetch(L6, from + b, 0).a, t.x), t.y);
}
Place place_at(ivec2 c) {
    Place q;
    q.colour = imageLoad(Proxy, c).rgb;
    q.n = vec4(measured(c, q.colour), clamp(imageLoad(Trust, c).r, 0.0, 1.0));
    const vec4 own = pair_at(pc.slot, c), other = pair_at(1u - pc.slot, c);
    q.was = other.rgb;
    q.late = other.a > own.a ? joined_late(own.a, other.a, usable_there(c)) : own.a;
''')
d('''        const vec4 n = imageLoad(Hist, c);
        if (n.a < 0.5) continue;
        const vec3 d = (keep ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb) - here, was = pair_ld(1u - pc.slot, c);
        const float t = 0.6 * exp(-dot(d, d) / 0.0016) * n.a * n.a;
        m += t * was; f += t * n.rgb; mf += t * dot(was, n.rgb); ff += t * dot(n.rgb, n.rgb); sum += t;
''','''        const float trust = clamp(imageLoad(Trust, c).r, 0.0, 1.0);
        if (trust < 0.5) continue;
        const vec3 colour = imageLoad(Proxy, c).rgb, n = measured(c, colour), d = colour - here, was = pair_at(1u - pc.slot, c).rgb;
        const float t = 0.6 * exp(-dot(d, d) / 0.0016) * trust * trust;
        m += t * was; f += t * n; mf += t * dot(was, n); ff += t * dot(n, n); sum += t;
''')
d('''void trusted_around(ivec2 ip, vec3 here, inout Known r) {
    const bool keep = (pc.flags & 268435456u) != 0u;
''','''void trusted_around(ivec2 ip, vec3 here, inout Known r) {
''')
# 0. adim: ne kadar once acildi
d('''// Step 0's 3 x 3: this frame's pixels and last frame's in the same place are read once for the group and its border of one
''','''// The two parts of how lately this place was uncovered (joined_late). With the depth guide the first is all of it.
float box_late(ivec2 at) { return unpackHalf2x16(s_mem[kMoved + 6u * uint(kBox * at.y + at.x) + 3u + 2u * (1u - pc.slot)]).y; }
vec2 lately(ivec2 ip, float trust, float stays) {
    const vec2 p = vec2(ip) + 0.5;
    const uvec2 mt = pc.mbase + min(uvec2(p * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u);
    const vec2 q = p + texelFetch(Motion, ivec2(mt), 0).xy * pc.mscale;
    if (!(all(greaterThanEqual(q, vec2(0.0))) && all(lessThan(q, vec2(pc.size))))) return vec2(0.0);
    // (the two places beside it as well: a game may widen its vectors over the outline of what is nearer, and the line of
    // the wall that took the figure's vector would pass for settled)
    const uint other = 1u - pc.slot;
    const ivec2 at = ivec2(q), end = ivec2(pc.size) - 1, k = at - box_first();
    const float had = in_box(k - 2, 5) ? max(box_late(k), max(box_late(k + 2), box_late(k - 2)))
                                       : max(src(other, at).a, max(src(other, min(at + 2, end)).a, src(other, max(at - 2, ivec2(0))).a));
    const float before = clamp(had - 1.0 / 6.0, 0.0, 1.0);
    if ((pc.flags & 2147483648u) != 0u) return vec2(texelFetch(DepthPrev, at, 0).r > 1.12 * max(imageLoad(DepthCur, ip).r, 1e-7) ? 1.0 : before, 0.0);
    return vec2(before, max(1.0 - smoothstep(0.25, 0.75, trust), smoothstep(0.25, 0.75, stays) * smoothstep(0.5, 2.0, distance(p, q))));
}
// Step 0's 3 x 3: this frame's pixels and last frame's in the same place are read once for the group and its border of one
''')
arasi('    if (kStep == 7u) {','    if (kStep == 2u) { work_out(); return; }','')
d('''        if ((pc.flags & 1u) != 0u) { look_around(); find_box(); barrier(); read_box(); barrier(); }
        if (live) body(px);
        if ((pc.flags & 536870912u) != 0u) pyramid_first(px, live);
        return;
''','''        const uint li = gl_LocalInvocationIndex;
        if (li < 4u) s_flag[li] = 0u;
        if ((pc.flags & 1u) != 0u) { look_around(); find_box(); barrier(); read_box(); }
        barrier();
        if (live) body(px);
        if ((pc.flags & 536870912u) != 0u) pyramid_first(px, live);
        if ((pc.flags & kSplit) != 0u) {   // for each 8 x 8 block: was any of it uncovered lately?
            barrier();
            const ivec2 row = (ivec2(pc.size) + 7) / 8, at = ivec2(gl_WorkGroupID.xy * 2u) + ivec2(li & 1u, li >> 1);
            if (li < 4u && all(lessThan(at, row))) imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, 0.0, 0.0, float(s_flag[li])));
        }
        return;
''')
d('''    if (joins) read_told();
    barrier();
    if (joins) { read_usable(L3, 3u); read_usable(L4, 4u); read_usable(L6, 6u); read_around(); read_known(); }
''','''    if (joins) { read_told(); read_usable(L6, 6u); }
    barrier();
    if (joins) { read_usable(L3, 3u); read_usable(L4, 4u); read_around(); read_known(); }
''')
# 4. adim: girdi
d('''        if (keep) imageStore(Base, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Proxy, ip).a));
        else imageStore(Proxy, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Base, ip).a));
        return;
''','''#ifdef LEMMY_SADE
        imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Proxy, ip).a));
#else
        if (keep) imageStore(Base, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Proxy, ip).a));
        else imageStore(Proxy, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Base, ip).a));
#endif
        return;
''')
# 0. adimin sonu
d('''        if((pc.flags&2u)!=0u && !raw_inside)age=0;
''','''        if((pc.flags&2u)!=0u && !raw_inside)age=0;
#ifdef LEMMY_SADE
        const bool apart = (pc.flags & kSplit) != 0u;
        const vec2 since = apart ? lately(ip, trust, stay) : vec2(0.0);
        if (since.x > 0.0 || since.y > 0.0) atomicOr(s_flag[2u * (gl_LocalInvocationID.y >> 3) + (gl_LocalInvocationID.x >> 3)], 1u);
#else
#endif
''')
d('''            st_meta(i,ip,v,i==pc.slot?stay:i==(pc.slot+1u)%pc.n?-(age+1):0);
''','''#ifdef LEMMY_SADE
            if (apart) { if (i == 0u) imageStore(D0, ip, vec4(v, pc.slot == 0u ? since.x : since.y)); else imageStore(D1, ip, vec4(v, pc.slot == 0u ? since.y : since.x)); }
            else
#else
#endif
            st_meta(i,ip,v,i==pc.slot?stay:i==(pc.slot+1u)%pc.n?-(age+1):0);
''')
d('''        if (keep) imageStore(Base, ip, vec4(clamp(z, 0.0, 1.0), b.a));
        else imageStore(Proxy, ip, vec4(clamp(z, 0.0, 1.0), b.a));
''','''#ifdef LEMMY_SADE
        if (apart) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
        imageStore(Base, ip, apart ? b : vec4(clamp(z, 0.0, 1.0), b.a));
#else
        if (keep) imageStore(Base, ip, vec4(clamp(z, 0.0, 1.0), b.a));
        else imageStore(Proxy, ip, vec4(clamp(z, 0.0, 1.0), b.a));
#endif
''')
# 1. adim
d('''        const vec4 a = imageLoad(Answer, ip), zin = keep ? imageLoad(Base, ip) : imageLoad(Proxy, ip),
                   b = keep ? imageLoad(Proxy, ip) : imageLoad(Base, ip);
        const vec3 fresh = a.rgb - zin.rgb;
''','''#ifdef LEMMY_SADE
        const bool apart = (pc.flags & kSplit) != 0u;
        const vec4 a = apart ? imageLoad(Raw, ip) : imageLoad(Answer, ip), b = imageLoad(Proxy, ip);
        const vec3 fresh = a.rgb - (!apart ? imageLoad(Base, ip).rgb : pc.slot == 0u ? clamp(b.rgb, 0.0, 1.0) : imageLoad(Put, ip).rgb);
#else
        const vec4 a = imageLoad(Answer, ip), zin = keep ? imageLoad(Base, ip) : imageLoad(Proxy, ip),
                   b = keep ? imageLoad(Proxy, ip) : imageLoad(Base, ip);
        const vec3 fresh = a.rgb - zin.rgb;
#endif
''')
d('''#ifdef LEMMY_SADE
        st_meta(pc.slot,ip,fresh,g_here);   // (the shared rule's lead, unused and 0, had this place)
#else
        st_meta(pc.slot,ip,fresh,history_lead);
#endif
        imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));
        if (keep) imageStore(Base, ip, b);
        else imageStore(Proxy, ip, b);
''','''#ifdef LEMMY_SADE
        if ((pc.flags & kSplit) != 0u) imageStore(Kept, ip, vec4(fresh, g_here));   // (Base holds the frame since step 0)
        else { st_meta(pc.slot, ip, fresh, g_here); imageStore(Base, ip, b); }
#else
        st_meta(pc.slot,ip,fresh,history_lead);
#endif
        imageStore(Answer, ip, vec4(clamp(o, 0.0, 1.0), a.a));
#ifdef LEMMY_SADE
#else
        if (keep) imageStore(Base, ip, b);
        else imageStore(Proxy, ip, b);
#endif
''')
open(sys.argv[2],'w',encoding='utf-8').write(s)
