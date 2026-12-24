"""h31d: 1. adimda iki pay dongusuz (grup okunduysa gecis sayisi 2'dir)"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h31c.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
i=s.index("        for (uint i = 0u; i < pc.n; ++i) {\n#ifdef LEMMY_SADE\n            const vec4 value"); j=s.index("#if STABLE_APPLY\n        if((pc.flags&16u)",i); print(s[i-420:j])
d("""        vec3 shown[2];   // the two passes' shares as displayed
#else
#endif
        for (uint i = 0u; i < pc.n; ++i) {
#ifdef LEMMY_SADE
            const vec4 value = i == pc.slot ? vec4(fresh, 0.0) : grouped ? vec4(stored, 0.0) : ld4(i, ip);
#else
            const vec4 value=i==pc.slot?vec4(fresh,0):ld4(i,ip);
#endif
""","""        vec3 shown[2];   // the two passes' shares as displayed
        if (grouped) {   // (the pair, without the loop)
            const uint other = 1u - pc.slot;
            vec3 v = stored;
            if (trust < 1.0) { v = mix(fresh, v, trust); st(other, ip, v); }
            shown[pc.slot] = fresh; shown[other] = joined(other, px, v, fresh, b.rgb);
            first = post(0u, o, o + shown[0]); o = post(1u, first, first + shown[1]);
        } else
#else
#endif
        for (uint i = 0u; i < pc.n; ++i) {
            const vec4 value=i==pc.slot?vec4(fresh,0):ld4(i,ip);
""")
d("""            if (i != pc.slot && pc.n == 2u && (pc.flags & 65536u) != 0u) v = joined(i, px, v, fresh, b.rgb);
            shown[i & 1u] = v;
""","""            shown[i & 1u] = v;
""")
open(R+'h31d.comp','w',encoding='utf-8').write(s)
