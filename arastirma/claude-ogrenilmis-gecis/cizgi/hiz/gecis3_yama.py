"""gecis3_yama.py KAYNAK(h21) CIKTI(h22) : obek satirlarini yerlestirme tek turda (deger degismez)"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''    int total = 0;
    for (int p = 0; p < 3; ++p)
        for (int b = 0; b < n * n; ++b) {
            const ivec2 at = ivec2(b % n, b / n);
            const int lines = int(s_told[b].z) + 1;
            if (int(at.x == 0 || at.x == n - 1) + int(at.y == 0 || at.y == n - 1) != p || lines < 2 || total + lines > kLines) continue;
            if (li == b) s_line[b] = uint(total);
            for (int j = li; j < 11 * (total + lines); j += 256) {
                if (j < 11 * total) continue;
                const vec4 v = imageLoad(D3, side() * (known_from() + at) + texel(j / 11 - total, j % 11));
                s_mem[kKnown + 2u * uint(j)] = packHalf2x16(v.rg); s_mem[kKnown + 2u * uint(j) + 1u] = packHalf2x16(v.ba);
            }
            total += lines;
        }
''','''    int total = 0, j = li;
    for (int i = 0; i < n * n; ++i) {
        const int b = int((n == 3 ? (i < 8 ? 0x62075314u : 0x8u) : i < 8 ? 0x7421A965u : 0xFC30EDB8u) >> (4 * (i & 7))) & 15, lines = int(s_told[b].z) + 1;
        if (lines < 2 || total + lines > kLines) continue;
        if (li == b) s_line[b] = uint(total);
        for (; j < 11 * (total + lines); j += 256) {
            const vec4 v = imageLoad(D3, side() * (known_from() + ivec2(b % n, b / n)) + texel(j / 11 - total, j % 11));
            s_mem[kKnown + 2u * uint(j)] = packHalf2x16(v.rg); s_mem[kKnown + 2u * uint(j) + 1u] = packHalf2x16(v.ba);
        }
        total += lines;
    }
''')
open(sys.argv[2],'w',encoding='utf-8').write(s)
n3=[int(c,16) for c in ('62075314'[::-1]+'8')]; n4=[int(c,16) for c in ('7421A965'[::-1]+'FC30EDB8'[::-1])]
k=lambda b,n:(b%n in(0,n-1))+(b//n in(0,n-1)); assert sorted(n3)==list(range(9)) and sorted(n4)==list(range(16)); assert [k(b,3) for b in n3]==sorted(k(b,3) for b in n3) and [k(b,4) for b in n4]==sorted(k(b,4) for b in n4); print(n3,n4)
