"""renk_yama.py KAYNAK(h28) CIKTI(h29) : 8 piksellik blokta her satirin rengi, blogun o parlakliktaki kendi piksellerinin ortalamasi"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''        const vec4 here = dark + up * more;
        const ivec2 to = wide_ * block_of(b), mid = wide_ * block_of(b) + wide_ / 2;
''','''        vec4 here = dark + up * more;
        const ivec2 to = wide_ * block_of(b), mid = wide_ * block_of(b) + wide_ / 2;
        if (side() == 8) {   // (a small picture: the mean of the block's own pixels of about this brightness, not the line through all of them)
            const float apart = max(uintBitsToFloat(s_mem[at + 9u]), 2.0 / 255.0);
            vec4 sum = vec4(here * 0.25);
            float count = 0.25;
            for (int q = 0; q < 64; ++q) {
                const ivec2 c = min(to + ivec2(q & 7, q >> 3), last);
                const vec4 v = vec4(imageLoad(Proxy, c).rgb, depth ? imageLoad(DepthCur, c).r : 0.0);
                const float l = dot(v.rgb, Y), w = max(1.0 - abs(l - me) / apart, 0.0);
                sum += w * vec4(v.rgb + (me - l), v.a); count += w;
            }
            here = sum / count;
        }
''')
open(sys.argv[2],'w',encoding='utf-8').write(s)
