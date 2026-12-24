"""halka_kucuk_yama.py KAYNAK(h25) CIKTI(h26) : kucuk resimde (8 piksellik blok) iki halka pikselin kendi yerinden okunur"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
a=s.index("// The like-coloured places on two rings around, 18 and 30 pixels off,"); b=s.index("// Step 2, for a group of 8 x 8 blocks. A block whose pixels all have both increments,",a)
eski=s[a:b]
s=s[:a]+'''void trusted_around(ivec2 ip, vec3 here, inout Known r) { rings_at(ip, here, r.ring_was, r.ring_now, r.ring_own); }
'''+s[b:]
govde=eski
def g(a,b,n=1):
    global govde
    assert govde.count(a)==n,(govde.count(a),a[:90]); govde=govde.replace(a,b)
g("void trusted_around(ivec2 ip, vec3 here, inout Known r) {","void rings_at(ivec2 ip, vec3 here, out vec4 ring_was, out vec4 ring_now, out float ring_own) {")
g("    r.ring_was = vec4(m, sum); r.ring_now = vec4(f, mf * each - dot(m, f)); r.ring_own = max(ff * each - dot(f, f), 0.0);","    ring_was = vec4(m, sum); ring_now = vec4(f, mf * each - dot(m, f)); ring_own = max(ff * each - dot(f, f), 0.0);")
d("vec3 joined(uint other, uvec2 px, vec3 old_share, vec3 fresh, vec3 here) {",govde+"vec3 joined(uint other, uvec2 px, vec3 old_share, vec3 fresh, vec3 here) {")
d("        rings_here(a, b, bb);\n","        if (kSide == 16u) rings_here(a, b, bb); else rings_at(ip, here, a, b, bb);   // (a small picture: from the pixel's own place)\n")
open(sys.argv[2],'w',encoding='utf-8').write(s)
