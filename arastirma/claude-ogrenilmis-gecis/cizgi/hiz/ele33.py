import sys,os
A=sys.argv[1] if len(sys.argv)>1 else 'h33'
sys.argv=['x','-']; exec(open('/home/claude/hiz/rv/yolstat.py').read().split("for v in (sys.argv[1:]")[0])
kay=open(f'{K}/{A}/il.comp',encoding='utf-8').read(); os.makedirs(f'{K}/ele',exist_ok=True)
def dene(ad,adim,L):
    s=kay
    for a,b in L:
        assert s.count(a)>=1,(ad,a[:70]); s=s.replace(a,b)
    open(f'{K}/ele/il.comp','w',encoding='utf-8').write(s)
    r=olc(derle('ele',adim,1,1,12288),adim); print(f"{ad:34s} adim {adim} komut {r['Instructions']} VALU {r['VALU']} VMEM {r['VMEM']} gecikme {r['Latency']} ters {r['Inverse Throughput']} VGPR {r['VGPRs']}",flush=True)
dene('tam',0,[])
dene('piramit katlari yok',0,[("        if (li < wide * wide && all(lessThan(c, size))) {\n            [[unroll]] for (uint i = 0u; i < 2u; ++i) {\n                const vec4 v = pyr_four(k - 1u,","        if (false) {\n            [[unroll]] for (uint i = 0u; i < 2u; ++i) {\n                const vec4 v = pyr_four(k - 1u,")])
dene('piramit yok',0,[("        if ((pc.flags & 536870912u) != 0u) pyramid_first(px, live);\n","")])
dene('cevre (around) yok',0,[("            around(ip, q, l, em, es, lo, hi, pq);\n","            l = em = es = 1.0; lo = hi = pq = b.rgb;\n")])
dene('kutu disi yedek yok',0,[("    if (in_box(at, 2)) {","    if (true) {"),("    if (in_box(k0, 4)) {","    if (true) {")])
dene('tam',1,[])
dene('duvara bakilmaz',1,[('            look_up(ip, b.rgb);\n','')])
dene('wall_here sifir',1,[("            const Told wall = wall_here();","            const Told wall = Told(vec3(0),vec3(0),vec3(0),vec3(0),vec3(0),vec3(0),vec3(0),0,0,0,0,0,0,0,0,0,0);")])
dene('kisa yol yok (hepsi guvenilir)',1,[("    if (usable && s_flag[0] == 0u) {","    if (false) {")])
dene('cizgilerin yeri yok',1,[("    find_known(from, has);","    has = bvec3(false);")])
dene('yerlerin yazilmasi yok',1,[("        if (i < 3 || four) keep_place(","        if (false) keep_place(")])
