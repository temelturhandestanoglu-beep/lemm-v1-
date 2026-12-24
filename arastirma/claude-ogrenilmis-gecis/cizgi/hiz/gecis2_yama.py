"""gecis2_yama.py KAYNAK(h19) CIKTI(h21) : dort obegin degerleri tek turda toplanir (deger degismez, islem azalir)"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("li = int(gl_LocalInvocationIndex), last = int(pc.size.x) - 1;","li = int(gl_LocalInvocationIndex);")
a=s.index("// Each value counts by what it was worked out from:"); b=s.index("#else\n#endif\n#ifdef LEMMY_SADE\n// Step 4's pull() for both passes at once.",a)
s=s[:a]+'''// Each value counts by what it was worked out from: the settled wall by how much of it was found, a line by its places, a ring by its weight.
struct Told { vec3 own, its, f, o, like_own, like_its, beside; float s, known, kept, one, pf, po, usual, of_it, found, by; };
Told wall_here() {
    vec4 own = vec4(0.0), its = own, f = own, o = own, p = own, like_own = own, like_its = own, beside = own;   // (sums; in the fourth what they count by, or a value of its own)
    float s = 0.0, one = 0.0, kept = 0.0;
    for (int k = 0; k < 4; ++k) {
        if (g_part[k].x + g_part[k].y < 0.002) continue;
        for (int l = 0; l < 2; ++l) {
            const uint a = g_from[k] + kEach * uint(l);
            const float w = g_part[k][l];
            const vec4 k0 = kept_line(a), k1 = kept_line(a + 2u), k2 = kept_line(a + 4u), k3 = kept_line(a + 6u), k4 = kept_line(a + 8u), k5 = kept_line(a + 10u), k7 = kept_line(a + 14u);
            const vec3 l6 = kept_line(a + 12u).rgb;
            const float known = w * k1.a, found = w * k5.a, by = w * k7.a;
            own += known * vec4(k0.rgb, 1.0); its.rgb += known * k1.rgb; kept += known * k2.a;
            f += w * k4.x * vec4(k2.rgb, 1.0); o += w * k4.y * vec4(k3.rgb, 1.0); one += w * k3.a; p.zw += w * k4.zw;
            like_own += found * vec4(k5.rgb, 1.0); like_its.rgb += found * l6; s += found * k0.a;
            beside += by * vec4(k7.rgb, 1.0);
        }
    }
    const float known = 1.0 / (own.a + 1e-7), found = 1.0 / (like_own.a + 1e-7);
    return Told(own.rgb * known, its.rgb * known, f.rgb / (f.a + 1e-7), o.rgb / (o.a + 1e-7), like_own.rgb * found, like_its.rgb * found, beside.rgb / (beside.a + 1e-7),
                s * found, own.a, kept * known, one, f.a, o.a, p.z, p.w, like_own.a, beside.a);
}
// (the two rings, 18 and 30 pixels off: the other pass's mean, this one's, how they vary together, this one by itself, the weight)
void rings_here(out vec4 was, out vec4 now, out float own) {
    was = now = vec4(0.0); own = 0.0;
    for (int k = 0; k < 8; ++k) {
        const uint a = g_from[k >> 1] + kEach * uint(k & 1);
        const vec4 k8 = kept_line(a + 16u), k9 = kept_line(a + 18u);
        const float by = g_part[k >> 1][k & 1] * k8.a;
        was += by * vec4(k8.rgb, 1.0); now += by * k9; own += by * kept_line(a + 12u).a;
    }
    const float each = 1.0 / (was.a + 1e-7);
    was.rgb *= each; now *= each; own *= each;
}
'''+s[b:]
d("vec4 known_at(int t);","void rings_here(out vec4 was, out vec4 now, out float own);")
d("        const vec4 a = known_at(8), b = known_at(9);   // (two rings, 18 and 30 pixels off, as step 2 found them)\n","        vec4 a, b; float bb;\n        rings_here(a, b, bb);\n")
d("tff += a.a * (known_at(6).a + dot(b.rgb, b.rgb))","tff += a.a * (bb + dot(b.rgb, b.rgb))")
d("            const vec4 k0 = known_at(0), k1 = known_at(1), k2 = known_at(2), k3 = known_at(3), k4 = known_at(4);\n","            const Told wall = wall_here();\n")
d("                const vec4 mine = known_at(5), beside = known_at(7);\n                const vec3 near = 0.6 * fresh + beside.rgb,","                const vec3 near = 0.6 * fresh + wall.beside,")
d("mix(g_fill, near + clamp(g_fill - near, -reach, reach), beside.a);","mix(g_fill, near + clamp(g_fill - near, -reach, reach), wall.by);")
d("mix(lone, known_at(6).rgb + k0.a * (fresh - mine.rgb), mine.a)","mix(lone, wall.like_its + wall.s * (fresh - wall.like_own), wall.found)")
d("            const float known = k1.a;\n            const vec3 to_f = k2.rgb - fresh, to_o = k3.rgb - oth;\n","            const float known = wall.known;\n            const vec3 to_f = wall.f - fresh, to_o = wall.o - oth;\n")
d("k4.z + k4.w * abs(k4.x * dot(to_f, Y) + k4.y * dot(to_o, Y))","wall.usual + wall.of_it * abs(wall.pf * dot(to_f, Y) + wall.po * dot(to_o, Y))")
d("mix(rest2 / (rest2 + 2.56), k2.a, known)), t = g_new * k3.a;\n            const vec3 own = k0.rgb, its = k1.rgb;","mix(rest2 / (rest2 + 2.56), wall.kept, known)), t = g_new * wall.one;\n            const vec3 own = wall.own, its = wall.its;")
d("mix(fresh + (open * k4.x) * to_f, own, t)","mix(fresh + (open * wall.pf) * to_f, own, t)")
d("mix(oth + (open * k4.x * k0.a * (1.0 - g_used)) * to_f + (open * k4.y * g_used) * to_o, its, t)","mix(oth + (open * wall.pf * wall.s * (1.0 - g_used)) * to_f + (open * wall.po * g_used) * to_o, its, t)")
open(sys.argv[2],'w',encoding='utf-8').write(s)
