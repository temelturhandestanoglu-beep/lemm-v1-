"""yarim_yama.py KAYNAK(h23) CIKTI(h24) : dort obegin degerleri yarim duyarlikli islemle toplanir (saklandiklari bicim; ekran kartinda iki deger bir komutta)"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("#extension GL_EXT_control_flow_attributes : require\n","#extension GL_EXT_control_flow_attributes : require\n#extension GL_EXT_shader_explicit_arithmetic_types_float16 : require\n")
d('''vec4 kept_line(uint a) { return vec4(unpackHalf2x16(s_mem[a]), unpackHalf2x16(s_mem[a + 1u])); }
''','''f16vec4 kept_line(uint a) { return f16vec4(unpackFloat2x16(s_mem[a]), unpackFloat2x16(s_mem[a + 1u])); }   // (worked with as it is stored)
''')
d('''        const vec3 gap = mix(kept_line(g_from[k] + 20u).rgb, kept_line(g_from[k] + kEach + 20u).rgb, u - i) - here;
''','''        const f16vec3 gap = 25.0hf * (mix(kept_line(g_from[k] + 20u).rgb, kept_line(g_from[k] + kEach + 20u).rgb, float16_t(u - i)) - f16vec3(here));
''')
d('''        const float w = near.x * near.y * (exp(-dot(gap, gap) / 0.0016) + 0.02);
''','''        const float w = near.x * near.y * float(exp(-dot(gap, gap)) + 0.02hf);
''')
a=s.index("struct Told { vec3 own, its,"); b=s.index("// (the two rings, 18 and 30 pixels off:",a)
s=s[:a]+'''struct Told { vec3 own, its, f, o, like, beside; float s, known, kept, one, pf, po, usual, of_it, found, by; };   // (like: the other pass where this one measured `fresh`)
Told wall_here(vec3 fresh_) {
    const f16vec3 fresh = f16vec3(fresh_);
    f16vec4 own = f16vec4(0.0hf), its = own, f = own, o = own, like = own, beside = own, rest = own;   // (sums; in the fourth what they count by. rest: s, usual, of_it, one)
    for (int k = 0; k < 4; ++k) {
        if (g_part[k].x + g_part[k].y < 0.002) continue;
        const f16vec2 part = f16vec2(g_part[k]);
        for (int l = 0; l < 2; ++l) {
            const uint a = g_from[k] + kEach * uint(l);
            const float16_t w = part[l];
            const f16vec4 k0 = kept_line(a), k1 = kept_line(a + 2u), k2 = kept_line(a + 4u), k3 = kept_line(a + 6u), k4 = w * kept_line(a + 8u), k5 = kept_line(a + 10u), k7 = kept_line(a + 14u);
            const float16_t known = w * k1.a, found = w * k5.a, by = w * k7.a;
            own += known * f16vec4(k0.rgb, 1.0hf); its += known * f16vec4(k1.rgb, k2.a);
            f += k4.x * f16vec4(k2.rgb, 1.0hf); o += k4.y * f16vec4(k3.rgb, 1.0hf);
            like += found * f16vec4(kept_line(a + 12u).rgb + k0.a * (fresh - k5.rgb), 1.0hf);
            beside += by * f16vec4(k7.rgb, 1.0hf);
            rest += f16vec4(found * k0.a, k4.zw, w * k3.a);
        }
    }
    const float known = 1.0 / (float(own.a) + 1e-7), found = 1.0 / (float(like.a) + 1e-7);
    return Told(vec3(own.rgb) * known, vec3(its.rgb) * known, vec3(f.rgb) / (float(f.a) + 1e-7), vec3(o.rgb) / (float(o.a) + 1e-7), vec3(like.rgb) * found, vec3(beside.rgb) / (float(beside.a) + 1e-7),
                float(rest.x) * found, float(own.a), float(its.a) * known, float(rest.w), float(f.a), float(o.a), float(rest.y), float(rest.z), float(like.a), float(beside.a));
}
'''+s[b:]
d('''        const vec4 k8 = kept_line(a + 16u), k9 = kept_line(a + 18u);
        const float by = g_part[k >> 1][k & 1] * k8.a;
        was += by * vec4(k8.rgb, 1.0); now += by * k9; own += by * kept_line(a + 12u).a;
''','''        const vec4 k8 = kept_line(a + 16u), k9 = kept_line(a + 18u);
        const float by = g_part[k >> 1][k & 1] * k8.a;
        was += by * vec4(k8.rgb, 1.0); now += by * k9; own += by * float(kept_line(a + 12u).a);
''')
d("const Told wall = wall_here();","const Told wall = wall_here(fresh);")
d("mix(lone, wall.like_its + wall.s * (fresh - wall.like_own), wall.found)","mix(lone, wall.like, wall.found)")
open(sys.argv[2],'w',encoding='utf-8').write(s)
