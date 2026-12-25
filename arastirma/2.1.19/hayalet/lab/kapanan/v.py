"""v.py CIKTI [k=v ..] : urundeki il.comp'tan denemelik kopya (urun agacina yazmaz).
bil=lo,hi   : gecmis ancak cevre ne oldugunu soyledigi kadar degisir (halka toplami lo..hi)
yum=s       : keskin renk eslesmesi yoksa piramit yerine genis renk cekirdegi (payda s)
yer=x,y     : acilan yerin gecmisi, 5x5'in ortasi (x,y) kadar otede (ayni yuzeyde) alinan bu kare: duz duvarda ayni sey, dokulu duvarda uymayan doku -> ag gecmise guvenmez, ama orada figurun sekli de yok
sapma=a,b   : halkadaki ayni renkli yerlerin artislari a..b koddan fazla ayrisiyorsa ya da yoksa gecmis yayimlanandaki gibi kalir
fark=a,b    : adim 0. Orada gorulen bu pikselden a..b koddan az farkliysa gecmis yayimlanandaki gibi kalir (ve soru hic sorulmaz)
even=a,b    : adim 4. Cevredeki ayni yuzeyin NR artislari (24 halka noktasi, renk secmeden) a..b koddan fazla ayrisiyorsa gecmis de dolgu da yayimlanandaki gibi kalir
bak=h0,h1,b0,b1,g0,g1 : halka, oyunun GECEN karesinden: ayni yuzeyde, o sirada gorunen 24 yer. Benzer renkte en az h0..h1 yer, onlarin artisi b0..b1 kodda, hepsininki g0..g1 kodda anlasiyorsa gecmis ve dolgu onlardan; yoksa ikisi de yayimlanandaki gibi
yerinde=0   : gecmis yerinde duranla (stay) hic degismez; yalniz halkanin soyledigi yer
yerinde=h   : yerinde duranla (stay) degismez, onun yerine orasi da halkaya sorulur (sormadan yayimlanandaki gibi kalir)
kaba=a,b    : 5x5'in en duz ceyregi a..b kodu gecen yerde gecmis yayimlanandaki gibi kalir"""
import sys
S='/home/claude/sade/kaynak/third_party/mochizuki/windows/shaders/renodx-fast/il.comp'; t=open(S,encoding='utf8').read(); A=dict(a.split('=') for a in sys.argv[2:])
def r(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:90]); t=t.replace(a,b)
r("""        const vec4 had = imageLoad(Hist, ip);
        if (had.a < 1.0) {   // (just""","""        vec4 had = imageLoad(Hist, ip);
        if (had.a < 1.0) {   // (just""")
if 'yum' in A:
    r("""            vec3 s0 = vec3(0.0), s1 = vec3(0.0);
            float sum = 0.0;
""","""            vec3 s0 = vec3(0.0), s1 = vec3(0.0), y0 = vec3(0.0), y1 = vec3(0.0);
            float sum = 0.0, wide = 0.0;
""")
    r("""                s0 += w * imageLoad(D0, c).rgb; s1 += w * imageLoad(D1, c).rgb; sum += w;
""","""                const vec3 d0 = imageLoad(D0, c).rgb, d1 = imageLoad(D1, c).rgb;
                const float ww = exp(-dot(gap, gap) / %s) * (k < 16 ? 1.0 : 0.5);
                s0 += w * d0; s1 += w * d1; sum += w; y0 += ww * d0; y1 += ww * d1; wide += ww;
"""%A['yum'])
    r("""            fill[0] = mix(fill[0], s0 / max(sum, 1e-4), known);""","""            const float about = smoothstep(0.2, 1.5, wide) * (1.0 - had.a);
            fill[0] = mix(fill[0], y0 / max(wide, 1e-4), about); fill[1] = mix(fill[1], y1 / max(wide, 1e-4), about);
            fill[0] = mix(fill[0], s0 / max(sum, 1e-4), known);""")
if 'bil' in A:
    lo,hi=A['bil'].split(',')
    r("""fill[1] = mix(fill[1], s1 / max(sum, 1e-4), known);
""","""fill[1] = mix(fill[1], s1 / max(sum, 1e-4), known);
            had.a = max(had.a, 1.0 - smoothstep(%s, %s, sum));
"""%(lo,hi))
if 'kaba' in A:
    a,b=A['kaba'].split(',')
    r("""            vec3 soft = vec3(0.0);
            float part = 0.0;
""","""            vec3 soft = vec3(0.0);
            float part = 0.0, one[4] = float[4](0.0, 0.0, 0.0, 0.0), two[4] = float[4](0.0, 0.0, 0.0, 0.0);
""")
    r("""                soft += w * beside; part += w;
            }
""","""                soft += w * beside; part += w;
                const float y = dot(beside, vec3(0.2126, 0.7152, 0.0722));
                [[unroll]] for (int m = 0; m < 4; ++m) if ((m & 1) == 0 ? d.x <= 0 : d.x >= 0) if (m < 2 ? d.y <= 0 : d.y >= 0) { one[m] += y; two[m] += y * y; }
            }
            float rough = 1.0;
            [[unroll]] for (int m = 0; m < 4; ++m) rough = min(rough, two[m] / 9.0 - one[m] * one[m] / 81.0);
            had.a = max(had.a, smoothstep(%s / 255.0, %s / 255.0, sqrt(max(rough, 0.0))));
"""%(a,b))
if 'yer' in A:
    x,y=map(int,A['yer'].split(','))
    r("""            const vec3 here = imageLoad(Proxy, ip).rgb;
            vec3 soft = vec3(0.0);
""","""            const vec3 here = imageLoad(Proxy, ip).rgb;
            const ivec2 far[4] = ivec2[4](ivec2(X, Y), ivec2(-X, -Y), ivec2(-Y, X), ivec2(Y, -X));
            const vec2 own = goes(vec2(ip) + 0.5);
            ivec2 from = ip;
            for (int k = 0; k < 4; ++k) {
                const ivec2 c = ip + far[k];
                if (all(greaterThanEqual(c, ivec2(0))) && all(lessThan(c, ivec2(pc.size))) && distance(goes(vec2(c) + 0.5), own) < 1.0) { from = c; break; }
            }
            const vec3 there = imageLoad(Proxy, from).rgb;
            vec3 soft = vec3(0.0);
""".replace('X',str(x)).replace('Y',str(y)))
    r("""const vec3 beside = imageLoad(Proxy, clamp(ip + d, ivec2(0), ivec2(pc.size) - 1)).rgb, gap = beside - here;""","""const vec3 beside = imageLoad(Proxy, clamp(from + d, ivec2(0), ivec2(pc.size) - 1)).rgb, gap = beside - there;""")
if 'sapma' in A:
    a,b=A['sapma'].split(',')
    r("""            vec3 s0 = vec3(0.0), s1 = vec3(0.0);
            float sum = 0.0;
""","""            vec3 s0 = vec3(0.0), s1 = vec3(0.0);
            float sum = 0.0, q1 = 0.0, q2 = 0.0;
""")
    r("""                s0 += w * imageLoad(D0, c).rgb; s1 += w * imageLoad(D1, c).rgb; sum += w;
""","""                const vec3 d0 = imageLoad(D0, c).rgb, d1 = imageLoad(D1, c).rgb;
                const float both = dot(d0 + d1, vec3(0.2126, 0.7152, 0.0722));
                s0 += w * d0; s1 += w * d1; sum += w; q1 += w * both; q2 += w * both * both;
""")
    r("""fill[1] = mix(fill[1], s1 / max(sum, 1e-4), known);
""","""fill[1] = mix(fill[1], s1 / max(sum, 1e-4), known);
            const float apart_ = sqrt(max(q2 / max(sum, 1e-4) - q1 * q1 / max(sum * sum, 1e-8), 0.0)) * 255.0;
            had.a = max(had.a, 1.0 - smoothstep(0.2, 1.0, sum) * (1.0 - smoothstep(%s, %s, apart_)));
"""%(a,b))
if 'fark' in A:
    a,b=map(float,A['fark'].split(','))
    r("""            if ((looks < 1.0 || stay > 0.0) && inside && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                still = stay; keeps = smoothstep(0.5, 1.0, looks);
            }
""","""            const vec3 lw = vec3(0.2126, 0.7152, 0.0722), unlike = pq - b.rgb, off = abs(vec3((was - own) / 9.0) + unlike - dot(unlike, lw));
            const float far = smoothstep(%.6f, %.6f, max(off.r, max(off.g, off.b)));
            if ((looks < 1.0 || stay > 0.0) && inside && far > 0.0 && hidden(vec2(ip) + 0.5, q, was, own)) {
                still = stay * far; keeps = mix(1.0, smoothstep(0.5, 1.0, looks), far);
            }
"""%(a/255,b/255))
if 'even' in A:
    a,b=map(float,A['even'].split(','))
    r("""            vec3 s0 = vec3(0.0), s1 = vec3(0.0);
            float sum = 0.0;
""","""            vec3 s0 = vec3(0.0), s1 = vec3(0.0);
            float sum = 0.0, many = 0.0, mean = 0.0, square = 0.0;
            const vec2 own = goes(vec2(ip) + 0.5);
""")
    r("""                s0 += w * imageLoad(D0, c).rgb; s1 += w * imageLoad(D1, c).rgb; sum += w;
            }
            const float known = smoothstep(0.2, 1.5, sum) * (1.0 - had.a);
""","""                const vec3 d0 = imageLoad(D0, c).rgb, d1 = imageLoad(D1, c).rgb;
                s0 += w * d0; s1 += w * d1; sum += w;
                if (distance(goes(vec2(c) + 0.5), own) >= 1.0 + 0.05 * length(own)) continue;
                const float part = k < 16 ? 1.0 : 0.5, d = dot(d0 + d1, vec3(0.2126, 0.7152, 0.0722));
                many += part; mean += part * d; square += part * d * d;
            }
            const float uneven = sqrt(max(square / max(many, 1e-3) - mean * mean / max(many * many, 1e-6), 0.0));
            had.a = max(had.a, 1.0 - smoothstep(2.0, 5.0, many) * smoothstep(0.2, 1.0, sum) * (1.0 - smoothstep(%.6f, %.6f, uneven)));
            const float known = smoothstep(0.2, 1.5, sum) * (1.0 - had.a);
"""%(a/255,b/255))
if 'bak' in A:
    h0,h1,b0,b1,g0,g1=map(float,A['bak'].split(','))
    i=t.index("            const vec3 here = pc.slot != 0u ? frame.rgb : imageLoad(Proxy, ip).rgb;\n"); j=t.index("fill[1] = mix(fill[1], s1 / max(sum, 1e-4), known);\n",i)+len("fill[1] = mix(fill[1], s1 / max(sum, 1e-4), known);\n")
    t=t[:i]+"""            const vec3 here = pc.slot != 0u ? frame.rgb : imageLoad(Proxy, ip).rgb, lw = vec3(0.2126, 0.7152, 0.0722);
            const vec2 own = goes(vec2(ip) + 0.5);
            vec3 s0 = vec3(0.0), s1 = vec3(0.0);
            vec3 like = vec3(0.0), all = vec3(0.0);   // (how many, their change, its square)
            for (int k = 0; k < kRings; ++k) {
                const ivec2 c = ip + (k < 16 ? kRing[k] : 2 * kRing[k - 8]), from = ivec2(floor(vec2(c) + 0.5 + own));
                if (any(lessThan(min(c, from), ivec2(0))) || any(greaterThanEqual(max(c, from), ivec2(pc.size)))) continue;
                if (distance(goes(vec2(c) + 0.5), own) >= 1.0 + 0.05 * length(own)) continue;   // (it moves otherwise: another thing)
                const vec3 now = imageLoad(Proxy, c).rgb, off = abs(now - texelFetch(BasePrev, from, 0).rgb), gap = now - here;
                if (max(off.r, max(off.g, off.b)) > 0.12) continue;   // (hidden a frame ago as well)
                const vec3 d0 = texelFetch(S0, from, 0).rgb, d1 = texelFetch(S1, from, 0).rgb;
                const float d = dot(d0 + d1, lw), part = k < 16 ? 1.0 : 0.5, w = part * exp(-dot(gap, gap) / 0.0016);
                s0 += w * d0; s1 += w * d1;
                like += w * vec3(1.0, d, d * d); all += part * vec3(1.0, d, d * d);
            }
            const vec2 mean = vec2(like.y / max(like.x, 1e-4), all.y / max(all.x, 1e-4));
            const vec2 apart = sqrt(max(vec2(like.z / max(like.x, 1e-4), all.z / max(all.x, 1e-4)) - mean * mean, vec2(0.0)));
            had.a = max(had.a, 1.0 - smoothstep(H0, H1, like.x) * (1.0 - smoothstep(B0, B1, apart.x)) * (1.0 - smoothstep(G0, G1, apart.y)));
            fill[0] = mix(fill[0], s0 / max(like.x, 1e-4), 1.0 - had.a); fill[1] = mix(fill[1], s1 / max(like.x, 1e-4), 1.0 - had.a);
""".replace('H0','%.4f'%h0).replace('H1','%.4f'%h1).replace('B0','%.6f'%(b0/255)).replace('B1','%.6f'%(b1/255)).replace('G0','%.6f'%(g0/255)).replace('G1','%.6f'%(g1/255))+t[j:]
if A.get('yerinde')=='0':
    assert t.count('still = stay * far; ')==1; t=t.replace('still = stay * far; ',''); assert t.count('if ((looks < 1.0 || stay > 0.0) && inside && far')==1; t=t.replace('if ((looks < 1.0 || stay > 0.0) && inside && far','if (looks < 1.0 && inside && far')
if A.get('yerinde')=='h':
    assert t.count('still = stay * far; keeps = mix(1.0, smoothstep(0.5, 1.0, looks), far);')==1; t=t.replace('still = stay * far; keeps = mix(1.0, smoothstep(0.5, 1.0, looks), far);','keeps = mix(1.0, min(smoothstep(0.5, 1.0, looks), 1.0 - stay), far);')
open(sys.argv[1],'w',encoding='utf8').write(t)
