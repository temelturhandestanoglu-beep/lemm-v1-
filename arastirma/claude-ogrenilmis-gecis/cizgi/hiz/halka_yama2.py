"""halka_yama2.py KAYNAK(h26) CIKTI(h27) : iki halka her boyda pikselin kendi yerinden; blok satiri 11 yerine 9 texel"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("        if (kSide == 16u) rings_here(a, b, bb); else rings_at(ip, here, a, b, bb);   // (a small picture: from the pixel's own place)\n","        rings_at(ip, here, a, b, bb);\n")
a=s.index("// (the two rings, 18 and 30 pixels off: the other pass's mean, this one's,"); b=s.index("#else\n#endif",a); s=s[:a]+s[b:]
d("void rings_here(out vec4 was, out vec4 now, out float own);\n","")
d("void trusted_around(ivec2 ip, vec3 here, inout Known r) { rings_at(ip, here, r.ring_was, r.ring_now, r.ring_own); }\n","")
d("        trusted_around(min(mid, last), here.rgb, r);\n","")
d("struct Known { vec3 own, its, f, o, like_own, like_its; vec4 beside, ring_was, ring_now; float s, found, known, kept, one, pf, po, usual, of_it, ring_own; };","struct Known { vec3 own, its, f, o, like_own, like_its; vec4 beside; float s, found, known, kept, one, pf, po, usual, of_it; };")
d("const vec4 all[11] = vec4[11](","const vec4 all[9] = vec4[9](")
d("vec4(r.like_its, r.ring_own), r.beside, r.ring_was, r.ring_now, here);","vec4(r.like_its, 0.0), r.beside, here);")
d("for (int t = 0; t < 11; ++t) keep_line(","for (int t = 0; t < 9; ++t) keep_line(")
d("// A block keeps eleven values for each in its own pixels of D3:","// A block keeps nine values for each in its own pixels of D3:")
d("int most() { return side() == 16 ? 8 : (pc.flags & kSame) != 0u ? 11 : 5; }","int most() { return side() == 16 ? 8 : (pc.flags & kSame) != 0u ? 11 : 7; }")
d("    const int i = 11 * k + t;\n","    const int i = 9 * k + t;\n",2)
d("const uint kKnown = 6832u, kEach = 22u;   // (a line of a block: eleven texels)\nconst int kLines = 51;","const uint kKnown = 6832u, kEach = 18u;   // (a line of a block: nine texels)\nconst int kLines = 62;")
d("        for (; j < 11 * (total + lines); j += 256) {","        for (; j < 9 * (total + lines); j += 256) {")
d("j / 11 - total, j % 11);","j / 9 - total, j % 9);")
d("mix(told_by(k, 0, 10).rgb, told_by(k, 1, 10).rgb, u - i)","mix(told_by(k, 0, 8).rgb, told_by(k, 1, 8).rgb, u - i)")
open(sys.argv[2],'w',encoding='utf-8').write(s)
