"""h31f: ortak bolumun kaynak metni yayimlanan metinle ayni kalsin (Sade'nin satirlari kendi #ifdef'inde)"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h31e.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("""#ifdef LEMMY_SADE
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
""","""#ifdef LEMMY_SADE
        const vec4 b = g_cur;
#else
        const vec4 b = keep ? imageLoad(Proxy, ip) : imageLoad(Base, ip);
#endif
        if ((pc.flags & 2u) != 0u) {
#ifdef LEMMY_SADE
            vec3 h = g_prev;
#else
            vec3 h = texelFetch(BasePrev, ip, 0).rgb;
#endif
""")
d("""            if (pc.slot != 0u) h = post(0u, h, h + g_stood[0].rgb);   // (a pair: only the first can be before it)
#else
            for (uint i = 0u; i < pc.slot && i < pc.n; ++i) h = post(i, h, h + STOOD(i).rgb);
#endif
            if (pc.slot < pc.n) h += STOOD(pc.slot).rgb;
""","""            if (pc.slot != 0u) h = post(0u, h, h + g_stood[0].rgb);   // (a pair: only the first can be before it)
            h += g_stood[pc.slot & 1u].rgb;
#else
            for (uint i = 0u; i < pc.slot && i < pc.n; ++i) h = post(i, h, h + src(i, ip).rgb);
            if (pc.slot < pc.n) h += src(pc.slot, ip).rgb;
#endif
""")
d("""            const float prior_lead=STOOD((pc.slot+pc.n-1u)%pc.n).a;
""","""#ifdef LEMMY_SADE
            const float prior_lead = g_stood[1u - pc.slot].a;
#else
            const float prior_lead=src((pc.slot+pc.n-1u)%pc.n,ip).a;
#endif
""")
d("""                vec3 err = abs(b.rgb - mix(pq, PREV_HERE, stay));
""","""#ifdef LEMMY_SADE
                vec3 err = abs(b.rgb - mix(pq, g_prev, stay));
#else
                vec3 err = abs(b.rgb - mix(pq, texelFetch(BasePrev, ip, 0).rgb, stay));
#endif
""")
d("""            const vec3 pv = mix(pq, PREV_HERE, stay), o = max(pv - hi, lo - pv);
""","""#ifdef LEMMY_SADE
            const vec3 pv = mix(pq, g_prev, stay), o = max(pv - hi, lo - pv);
#else
            const vec3 pv = mix(pq, texelFetch(BasePrev, ip, 0).rgb, stay), o = max(pv - hi, lo - pv);
#endif
""")
d("else cached = STOOD(pc.slot).rgb; }","else cached = g_stood[pc.slot & 1u].rgb; }")
d("""        if((pc.flags&1u)==0u)g_prev_alpha=STOOD(pc.slot).a;
        if(stay>0) {cached=mix(cached,STOOD(pc.slot).rgb,stay);g_prev_alpha=mix(g_prev_alpha,STOOD(pc.slot).a,stay);}
""","""#ifdef LEMMY_SADE
        if ((pc.flags & 1u) == 0u) g_prev_alpha = g_stood[pc.slot & 1u].a;
        if (stay > 0.0) { cached = mix(cached, g_stood[pc.slot & 1u].rgb, stay); g_prev_alpha = mix(g_prev_alpha, g_stood[pc.slot & 1u].a, stay); }
#else
        if((pc.flags&1u)==0u)g_prev_alpha=src(pc.slot,ip).a;
        if(stay>0) {cached=mix(cached,src(pc.slot,ip).rgb,stay);g_prev_alpha=mix(g_prev_alpha,src(pc.slot,ip).a,stay);}
#endif
""")
d("(pc.flags & 1u) != 0u ? moved_slot(i, q).rgb : STOOD(i).rgb;","(pc.flags & 1u) != 0u ? moved_slot(i, q).rgb : g_stood[i & 1u].rgb;")
d("""            if(stay>0 && i!=pc.slot)v=mix(v,STOOD(i).rgb,stay);
#ifdef LEMMY_SADE
            if (i < 2u)""","""#ifdef LEMMY_SADE
            if (stay > 0.0 && i != pc.slot) v = mix(v, g_stood[i & 1u].rgb, stay);
#else
            if(stay>0 && i!=pc.slot)v=mix(v,src(i,ip).rgb,stay);
#endif
#ifdef LEMMY_SADE
            if (i < 2u)""")
assert 'STOOD' not in s and 'PREV_HERE' not in s
open(R+'h31f.comp','w',encoding='utf-8').write(s)
