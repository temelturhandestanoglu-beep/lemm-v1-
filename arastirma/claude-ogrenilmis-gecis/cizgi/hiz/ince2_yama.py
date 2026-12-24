"""ince2_yama.py KAYNAK(h16) CIKTI(h17) : (A) ilk gecisin girdisi karenin kendisiyse ayrica yazilmaz; (C) piramit, az once yazilani geri okumaz"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''const uint kSplit = 4096u;
''','''const uint kSplit = 4096u, kSame = 8192u;   // (kSame: the first pass's turn, and the frame is in 0..1 as it is: Base serves as its input)
''')
d('''// Reject non-finite and extreme sentinels''','''#ifdef LEMMY_SADE
// (cut to a half, as a picture of halves takes it)
vec4 as_stored(vec4 v) {
    return mix(uintBitsToFloat(floatBitsToUint(v) & 0xFFFFE000u), trunc(v * 16777216.0) / 16777216.0, lessThan(abs(v), vec4(6.103515625e-5)));
}
vec4 g_moved[2];   // step 0's results for its pyramid: the increments moved here, and in alpha how far they are to be trusted
#else
#endif
// Reject non-finite and extreme sentinels''')
d('''// (cut to a half, as a picture of halves takes it: a level is made from what the picture of the one before holds)
vec4 as_stored(vec4 v) {
    return mix(uintBitsToFloat(floatBitsToUint(v) & 0xFFFFE000u), trunc(v * 16777216.0) / 16777216.0, lessThan(abs(v), vec4(6.103515625e-5)));
}
''','')
d('''// step 6. Each place is a quarter of the sum of four places of the level before, as they are stored: pyr1's and il_pp.comp's values.
''','''// step 6. Each place is a quarter of the sum of four places of the level before, as stored there: pyr1's and il_pp.comp's values.
''')
d('''    const float w = live ? imageLoad(Trust, ip).r : 0.0;
    const vec4 mine[2] = vec4[2](live ? vec4(imageLoad(D0, ip).rgb * w, w) : vec4(0.0), live ? vec4(imageLoad(D1, ip).rgb * w, w) : vec4(0.0));
    barrier();   // (from here on s_mem holds the pyramid)
    pyr_put(0u, li, mine[0]); pyr_put(1u, li, mine[1]);
''','''    const float w = live ? g_moved[0].a : 0.0;
    barrier();   // (from here on s_mem holds the pyramid)
    pyr_put(0u, li, live ? vec4(g_moved[0].rgb * w, w) : vec4(0.0)); pyr_put(1u, li, live ? vec4(g_moved[1].rgb * w, w) : vec4(0.0));
''')
d('''            if (apart) { if (i == 0u) imageStore(D0, ip, vec4(v, pc.slot == 0u ? since.x : since.y)); else imageStore(D1, ip, vec4(v, pc.slot == 0u ? since.y : since.x)); }
''','''            if (i < 2u) g_moved[i] = as_stored(vec4(v, trust));
            if (apart) { if (i == 0u) imageStore(D0, ip, vec4(v, pc.slot == 0u ? since.x : since.y)); else imageStore(D1, ip, vec4(v, pc.slot == 0u ? since.y : since.x)); }
''')
d('''        if (apart) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
''','''        if (apart && (pc.flags & kSame) == 0u) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
''')
d('''        imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Proxy, ip).a));
''','''        if (pc.slot != 0u) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), imageLoad(Proxy, ip).a));   // (the first pass's holds no increment)
''')
open(sys.argv[2],'w',encoding='utf-8').write(s)
