"""kopyasiz_yama.py KAYNAK(h22) CIKTI(h23) : bu karenin resmi sonraki kare icin kopyalanmaz, durdugu yerde kalir (motor iki resmi degistirir)"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''// while it writes: the network's input (Put; Base holds the frame itself from step 0 on), the network's answer as it came (Raw;
''','''// while it writes: the network's input (Put; the frame itself stays in Proxy), the network's answer as it came (Raw;
''')
d('''const uint kSplit = 4096u, kSame = 8192u;   // (kSame: the first pass's turn, and the frame is in 0..1 as it is: Base serves as its input)
''','''const uint kSplit = 4096u, kSame = 8192u;   // (kSame: the frame is in 0..1 as it is: it is the first pass's input itself, and is kept where it lies for the next frame; else Base gets a copy)
''')
d('''        if (apart && (pc.flags & kSame) == 0u) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
        imageStore(Base, ip, apart ? b : vec4(clamp(z, 0.0, 1.0), b.a));
''','''        const bool same = apart && (pc.flags & kSame) != 0u;
        if (apart && !(same && pc.slot == 0u)) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
        if (!same) imageStore(Base, ip, apart ? b : vec4(clamp(z, 0.0, 1.0), b.a));
''')
d("imageStore(Kept, ip, vec4(fresh, g_here));   // (Base holds the frame since step 0)","imageStore(Kept, ip, vec4(fresh, g_here));")
open(sys.argv[2],'w',encoding='utf-8').write(s)
