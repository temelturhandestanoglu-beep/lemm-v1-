"""c1.py CIKTI [k=v..] : seceneğin golgelendiricisi, derinlik yerine 'ayni yerden gelen baska piksel' kurali. Urun agacindaki il.comp'tan uretir, agaca yazmaz."""
import sys
S='/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast/il.comp'; t=open(S,encoding='utf8').read(); ayar=dict(a.split('=') for a in sys.argv[2:]); A=lambda k,v:ayar.get(k,v)
def r(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:80]); t=t.replace(a,b)
r("""vec3 had_here() { return had_of(g_prev, g_stood[0].rgb, g_stood[1].rgb); }
#endif
""","""vec3 had_here() { return had_of(g_prev, g_stood[0].rgb, g_stood[1].rgb); }
// Was something else seen a frame ago where this pixel's content comes from? Then another pixel of this frame comes from the very
// same place, by another vector, and looks more like what was seen there. Every vector is this frame's: a camera that gathers speed
// changes nothing. No depth: Cronos gives none this stage can take. Asked only where the colours do not fit. (Its vector is
// looked for on rings around: what uncovers a place stands beside it.)
vec2 goes(vec2 p) { return texelFetch(Motion, ivec2(moves_at(clamp(p, vec2(0.0), vec2(pc.size) - 0.001))), 0).xy * pc.mscale; }
bool hidden(vec2 p, vec2 q, float was, float own) {
    const vec2 v = q - p;
    const float other = OTHER;
    float reach = REACH;
    for (int look = -1; look < 8 * RINGS; ++look) {   // (first the vector given at that place itself: a camera turning around a figure)
            if (look > 0 && (look & 7) == 0) reach *= GROW;
            vec2 u = goes(look < 0 ? q : p + reach * WAYS[look & 7]);
            if (!valid_move(u) || distance(u, v) < other) continue;
            const vec2 again = goes(q - u);
            if (valid_move(again) && distance(again, v) >= other) u = again;
            // (that place itself or one beside it: the history is read over a few pixels)
            for (int i = 0; i < 5; ++i) {
                const vec2 s = q - u + (i == 0 ? vec2(0.0) : vec2((i & 1) != 0 ? -1.0 : 1.0, i < 3 ? -1.0 : 1.0)), its = goes(s);
                if (!valid_move(its) || distance(its, v) < other || distance(s + its, q) > 1.5 || any(lessThan(s, vec2(0.0))) || any(greaterThan(s, vec2(pc.size)))) continue;
                float sum = 0.0;
                [[unroll]] for (int j = 0; j < 9; ++j) {
                    const ivec2 c = clamp(ivec2(s) + ivec2(j % 3, j / 3) - 1, ivec2(0), ivec2(pc.size) - 1);
                    sum += dot((pc.flags & 268435456u) != 0u ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb, vec3(0.2126, 0.7152, 0.0722));
                }
                // (what was seen there lies between this pixel's and that one's: how much of the way)
                const float share = (was - own) / (abs(sum - own) < 1e-4 ? 1e-4 : sum - own);
                if (share > LOWEST && share < 4.0) return true;
                break;
            }
    }
    return false;
}
#endif
""".replace("            const vec2 way = vec2(k < 4 ? k - 1 : k - 6, k < 4 ? k == 0 || k == 2 ? 0 : 1 : -1);\n","").replace('OTHER',A('other','1.0 + 0.05 * length(v)')).replace('REACH',A('reach','3.0')).replace('RINGS',A('rings','6')).replace('GROW',A('grow','2.5')).replace('LOWEST',A('lowest','0.25')))
r("vec2 goes(vec2 p) {","const vec2 WAYS[8] = vec2[8](vec2(1.0, 0.0), vec2(-1.0, 0.0), vec2(0.0, 1.0), vec2(0.0, -1.0), vec2(0.7, 0.7), vec2(-0.7, -0.7), vec2(0.7, -0.7), vec2(-0.7, 0.7));\nvec2 goes(vec2 p) {")
r("""        float looks = 1.0;       // (what the colours alone say of it)
""","""        float looks = 1.0;       // (what the colours alone say of it)
        float was = 0.0, own = 0.0;   // (the brightness of nine places, summed: last frame's there, and this frame's here)
""")
r("""            em = abs(l - em) / 9.0; es = abs(l - es) / 9.0;
""","""#ifdef LEMMY_SADE_GHOST
            was = em; own = l;
#endif
            em = abs(l - em) / 9.0; es = abs(l - es) / 9.0;
""")
r("""            if ((looks < 1.0 || stay > 0.0) && inside && (pc.flags & 16384u) != 0u) {
                const ivec2 b0 = ivec2(floor(q - 0.5)), end = ivec2(pc.size) - 1;
                float near = 0.0;
                [[unroll]] for (int k = 0; k < 4; ++k) near = max(near, texelFetch(DepthPrev, clamp(b0 + ivec2(k & 1, k >> 1), ivec2(0), end), 0).r);
                if (near > 1.12 * max(imageLoad(DepthCur, ip).r, 1e-7)) { still = stay; keeps = smoothstep(0.5, 1.0, looks); }
            }
""","""            if ((looks < 1.0 || stay > 0.0) && inside && abs(own - was) > %s && hidden(vec2(ip) + 0.5, q, was, own)) { still = stay; keeps = smoothstep(0.5, 1.0, looks); }
"""%A('en_az','0.09'))
open(sys.argv[1],'w',encoding='utf8').write(t)
