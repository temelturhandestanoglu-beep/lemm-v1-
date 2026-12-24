"""h31e: 0. adimda iki artim dongusuz, kutunun disi iki resimden dogrudan"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h31d.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("""    const ivec2 hi = ivec2(pc.size) - 1;
    return mix(mix(src(i, clamp(i0, ivec2(0), hi)), src(i, clamp(i0 + ivec2(1, 0), ivec2(0), hi)), w.x),
               mix(src(i, clamp(i0 + ivec2(0, 1), ivec2(0), hi)), src(i, clamp(i0 + ivec2(1, 1), ivec2(0), hi)), w.x), w.y);
""","""    const ivec2 hi = ivec2(pc.size) - 1, c0 = clamp(i0, ivec2(0), hi), c1 = clamp(i0 + ivec2(1, 0), ivec2(0), hi), c2 = clamp(i0 + ivec2(0, 1), ivec2(0), hi), c3 = clamp(i0 + ivec2(1, 1), ivec2(0), hi);
    vec4 a, b, c, d;
    if (i == 0u) { a = texelFetch(S0, c0, 0); b = texelFetch(S0, c1, 0); c = texelFetch(S0, c2, 0); d = texelFetch(S0, c3, 0); }
    else { a = texelFetch(S1, c0, 0); b = texelFetch(S1, c1, 0); c = texelFetch(S1, c2, 0); d = texelFetch(S1, c3, 0); }
    return mix(mix(a, b, w.x), mix(c, d, w.x), w.y);
""")
d("""                                       : max(src(other, at).a, max(src(other, min(at + 2, end)).a, src(other, max(at - 2, ivec2(0))).a));""",
"""                                       : max(late_at(other, at), max(late_at(other, min(at + 2, end)), late_at(other, max(at - 2, ivec2(0)))));""")
d("""vec2 lately(ivec2 ip, float trust, float stays) {""","""float late_at(uint i, ivec2 c) { return i == 0u ? texelFetch(S0, c, 0).a : texelFetch(S1, c, 0).a; }
vec2 lately(ivec2 ip, float trust, float stays) {""")
d("""            for (uint i = 0u; i < pc.slot && i < pc.n; ++i) h = post(i, h, h + STOOD(i).rgb);
""","""#ifdef LEMMY_SADE
            if (pc.slot != 0u) h = post(0u, h, h + g_stood[0].rgb);   // (a pair: only the first can be before it)
#else
            for (uint i = 0u; i < pc.slot && i < pc.n; ++i) h = post(i, h, h + STOOD(i).rgb);
#endif
""")
i=s.index("        for (uint i = 0u; i < pc.n; ++i) {\n            // moved: bilinear"); j=s.index("#ifdef LEMMY_SADE\n        const bool same",i)
eski=s[i:j]; print(eski)
yeni="""#ifdef LEMMY_SADE
        if (apart) {   // (the pair, without the loop; it always moves)
            vec3 w = !inside ? vec3(0.0) : moved_slot(1u - pc.slot, q).rgb;
            if (stay > 0.0) w = mix(w, g_stood[1u - pc.slot].rgb, stay);
            const vec4 one = vec4(pc.slot == 0u ? cached : w, pc.slot == 0u ? since.x : since.y), two = vec4(pc.slot == 0u ? w : cached, pc.slot == 0u ? since.y : since.x);
            g_moved[0] = as_stored(vec4(one.rgb, trust)); g_moved[1] = as_stored(vec4(two.rgb, trust));
            imageStore(D0, ip, one); imageStore(D1, ip, two);
            if (pc.slot != 0u) z = post(0u, z, z + trust * one.rgb);
        } else
#else
#endif
"""+eski
yeni=yeni.replace("            if (apart) { if (i == 0u) imageStore(D0, ip, vec4(v, pc.slot == 0u ? since.x : since.y)); else imageStore(D1, ip, vec4(v, pc.slot == 0u ? since.y : since.x)); }\n            else\n","")
s=s[:i]+yeni+s[j:]
open(R+'h31e.comp','w',encoding='utf-8').write(s)
