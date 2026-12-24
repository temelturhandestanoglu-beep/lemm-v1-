"""kucuk_yama.py KAYNAK(h26) CIKTI(h28) : 8 piksellik blokta satir 9 texel (halkasiz), blok basina 14 parlaklik degeri; 16'lik blok ayni"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("kStep == 2u ? 5594u","kStep == 2u ? 5786u")
d("64 blocks of 12, 704 colours to work out,","64 blocks of 12, 896 colours to work out,")
d("kRows = 5549u;","kRows = 5741u;")
d('''// A block keeps eleven values for each in its own pixels of D3: a row of a block of 16. In a block of 8 they lie one after the other,
// and from the 65th on in Base, which holds nothing where the frame stays in Proxy (kSame).
int most() { return side() == 16 ? 8 : (pc.flags & kSame) != 0u ? 11 : 5; }
''','''// A block of 16 keeps eleven values for each in a row of its own pixels of D3. In a block of 8 they are nine (without the rings) and
// lie one after the other, from the 65th on in Base, which holds nothing where the frame stays in Proxy (kSame).
int values() { return side() == 16 ? 11 : 9; }
int most() { return side() == 16 ? 8 : (pc.flags & kSame) != 0u ? 14 : 7; }
''')
d("    const int i = 11 * k + t;\n","    const int i = 9 * k + t;\n",2)
d("        trusted_around(min(mid, last), here.rgb, r);\n","        if (side() == 16) trusted_around(min(mid, last), here.rgb, r); else { r.ring_was = r.ring_now = vec4(0.0); r.ring_own = 0.0; }\n")
d(", r.beside, r.ring_was, r.ring_now, here);",", r.beside, here, r.ring_was, r.ring_now);")
d("for (int t = 0; t < 11; ++t) keep_line(","for (int t = 0; t < values(); ++t) keep_line(")
d("mix(told_by(k, 0, 10).rgb, told_by(k, 1, 10).rgb, u - i)","mix(told_by(k, 0, 8).rgb, told_by(k, 1, 8).rgb, u - i)")
d("const vec4 k8 = told_by(k >> 1, k & 1, 8), k9 = told_by(k >> 1, k & 1, 9);","const vec4 k8 = told_by(k >> 1, k & 1, 9), k9 = told_by(k >> 1, k & 1, 10);")
open(sys.argv[2],'w',encoding='utf-8').write(s)
