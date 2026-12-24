"""yama_a2.py [R0] [AD] : a1 + benzer renkli uzak duvarin guvenilirligi: agin oradaki cevabi yerden yere ne kadar dagiliyorsa o kadar az sayilir, yerine hemen yandaki guvenilen yerlerin dogrusu"""
import sys
R0=sys.argv[1] if len(sys.argv)>1 else '20.0'; AD=sys.argv[2] if len(sys.argv)>2 else 'a2'
s=open('/home/claude/serit/il-a1.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:100]); s=s.replace(a,b)
d("struct Known { vec3 own, its, f, o, like_own, like_its; vec4 beside, ring_was, ring_now; float s, found, known, kept, one, pf, po, usual, of_it, ring_own; };","struct Known { vec3 own, its, f, o, like_own, like_its; vec4 beside, ring_was, ring_now; float s, found, known, kept, one, pf, po, usual, of_it, ring_own, sure; };")
d("    r.kept = rest * rest / (rest * rest + 9.0);\n",f"    r.kept = rest * rest / (rest * rest + 9.0);\n    r.sure = 1.0 / (1.0 + (rest / {R0}) * (rest / {R0}));   // (places of one colour the network treats differently are different things: their mean tells little)\n")
d("r.beside, here, r.ring_was, r.ring_now);","r.beside, vec4(here.rgb, r.sure), r.ring_was, r.ring_now);")
d("int g_line = 0;","float g_sure = 0.0;\nint g_line = 0;")
d("        const vec3 gap = mix(told_by(k, 0, 8).rgb, told_by(k, 1, 8).rgb, up) - here;\n","        const vec4 about = mix(told_by(k, 0, 8), told_by(k, 1, 8), up);\n        const vec3 gap = about.rgb - here;\n")
d("        g_part[k] = w * vec2(1.0 - up, up); sum += w;\n    }\n    [[unroll]] for (int k = 0; k < 4; ++k) g_part[k] /= max(sum, 1e-6);\n","        g_part[k] = w * vec2(1.0 - up, up); sum += w; g_sure += w * about.a;\n    }\n    [[unroll]] for (int k = 0; k < 4; ++k) g_part[k] /= max(sum, 1e-6);\n    g_sure /= max(sum, 1e-6);\n")
d("                const vec3 near = 0.6 * fresh + wall.beside, reach = vec3(2.0 / 255.0);\n","                const vec3 near = 0.6 * fresh + g_sure * wall.beside, reach = vec3(2.0 / 255.0);\n")
d("                oth = mix(oth, mix(lone, wall.like_its + wall.s * (fresh - wall.like_own), wall.found), unknown);\n","                const vec3 like = mix(lone, wall.like_its + wall.s * (fresh - wall.like_own), g_sure * wall.found);\n                oth = mix(oth, mix(like, wall.o, (1.0 - g_sure) * wall.po), unknown);\n")
open(f'/home/claude/serit/il-{AD}.comp','w',encoding='utf-8').write(s); print('yazildi',AD,R0)
