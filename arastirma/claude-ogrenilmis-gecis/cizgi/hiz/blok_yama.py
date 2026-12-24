"""blok_yama.py KAYNAK(h23) CIKTI(h25) : blok boyu boru hattina sabit olarak verilir (16'da deger degismez, islem azalir); 8 piksellik blokta 4 yerine 11 parlaklik degeri, adim 1 onlari resimden okur"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''layout(constant_id = 0) const uint kStep = 1u;   // (steps 0, 2, 4 and 6 are always specialised)
''','''layout(constant_id = 0) const uint kStep = 1u;   // (steps 0, 2, 4 and 6 are always specialised)
layout(constant_id = 1) const uint kSide = 16u;   // (pixels across a block of step 2's: 16, in a picture narrower than 1440 pixels 8)
''')
d("const uint kMem = kStep == 2u ? 5402u : kStep == 0u ? 4524u : kStep == 4u ? 676u : kStep == 1u ? 7954u : kStep == 6u ? 2048u : 1u;",
  "const uint kMem = kStep == 2u ? 5594u : kStep == 0u ? 4524u : kStep == 4u ? 676u : kStep == 1u ? (kSide == 16u ? 7954u : 6832u) : kStep == 6u ? 2048u : 1u;")
d('''// s_mem: 453 places of 9 words (before them: the blocks' sums), 64 blocks of 12, 512 colours to work out, 45 rows of places that count
''','''// s_mem: 453 places of 9 words (before them: the blocks' sums), 64 blocks of 12, 704 colours to work out, 45 rows of places that count
''')
d("const uint kBlocks = 4077u, kTasks = 4845u, kRows = 5357u;","const uint kBlocks = 4077u, kTasks = 4845u, kRows = 5549u;")
d("int side() { return pc.size.x >= 1440u ? 16 : 8; }   // (a block's)","int side() { return int(kSide); }   // (a block's)")
d('''int most() { return side() == 16 ? 8 : 4; }   // (a block keeps 16 texels of its own for each: a line of it, or two)
ivec2 texel(int k, int t) { return side() == 16 ? ivec2(t, k) : ivec2(t & 7, 2 * k + (t >> 3)); }
''','''// A block keeps eleven values for each in its own pixels of D3: a row of a block of 16. In a block of 8 they lie one after the other,
// and from the 65th on in Base, which holds nothing where the frame stays in Proxy (kSame).
int most() { return side() == 16 ? 8 : (pc.flags & kSame) != 0u ? 11 : 5; }
void keep_line(ivec2 to, int k, int t, vec4 v) {
    if (side() == 16) { imageStore(D3, to + ivec2(t, k), v); return; }
    const int i = 11 * k + t;
    const ivec2 at = to + ivec2(i & 7, (i >> 3) & 7);
    if (i < 64) imageStore(D3, at, v); else imageStore(Base, at, v);
}
vec4 line_kept(ivec2 from, int k, int t) {
    if (side() == 16) return imageLoad(D3, from + ivec2(t, k));
    const int i = 11 * k + t;
    const ivec2 at = from + ivec2(i & 7, (i >> 3) & 7);
    return i < 64 ? imageLoad(D3, at) : imageLoad(Base, at);
}
''')
d("for (int t = 0; t < 11; ++t) imageStore(D3, to + texel(int(k), t), all[t]);","for (int t = 0; t < 11; ++t) keep_line(to, int(k), t, all[t]);")
a=s.index("// Step 1: what step 2 worked out for the group's one block, or its 2 x 2,"); b=s.index("// Each value counts by what it was worked out from:",a)
s=s[:a]+'''// Step 1: what step 2 worked out for the group's block and those around it. A pixel takes it from the four blocks whose middles lie
// around it, so that nothing jumps where one block ends and the next begins: from each at the pixel's own brightness, and less the
// farther the colour it was worked out for is from the pixel's. Blocks of 16: their lines are read once for all of the group's pixels,
// its own block's first, then those beside, then the corners (should there not be room for all, a corner is left out). Blocks of 8, in
// a small picture, have more lines than there is room for: each pixel reads its own.
const uint kKnown = 6832u, kEach = 22u;   // (a line of a block: eleven texels)
const int kLines = 51;
shared vec4 s_told[16];
shared uint s_line[16];   // where a block's lines begin (kLines: it has none here)
int each_way() { return 16 / side(); }   // (the group's blocks)
int beside_way() { return each_way() + 2; }   // (with those around)
ivec2 known_from() { return ivec2(gl_WorkGroupID.xy) * each_way() - 1; }
void read_told() {
    const int b = int(gl_LocalInvocationIndex), n = beside_way();
    if (b >= n * n) return;
    const ivec2 at = known_from() + ivec2(b % n, b / n);
    s_told[b] = all(greaterThanEqual(at, ivec2(0))) && all(lessThan(at, blocks())) ? imageLoad(StableCur, at) : vec4(0.0);
}
int own_block(ivec2 ip) { const ivec2 at = min(ip / side(), blocks() - 1) - known_from(); return beside_way() * at.y + at.x; }
void read_known() {
    if (side() != 16) return;
    const int li = int(gl_LocalInvocationIndex);
    if (li < 9) s_line[li] = uint(kLines);
    if (s_told[own_block(min(ivec2(gl_WorkGroupID.xy * 16u), ivec2(pc.size) - 1))].z < 0.5) return;
    int total = 0, j = li;
    for (int i = 0; i < 9; ++i) {
        const int b = int((i < 8 ? 0x62075314u : 0x8u) >> (4 * (i & 7))) & 15, lines = int(s_told[b].z) + 1;
        if (lines < 2 || total + lines > kLines) continue;
        if (li == b) s_line[b] = uint(total);
        for (; j < 11 * (total + lines); j += 256) {
            const vec4 v = line_kept(16 * (known_from() + ivec2(b % 3, b / 3)), j / 11 - total, j % 11);
            s_mem[kKnown + 2u * uint(j)] = packHalf2x16(v.rg); s_mem[kKnown + 2u * uint(j) + 1u] = packHalf2x16(v.ba);
        }
        total += lines;
    }
}
int g_line = -1;   // (-1: not looked up yet)
ivec3 g_from[4];   // where the line below the pixel's brightness lies: in s_mem (blocks of 16), or the block's first pixel and its line
vec2 g_part[4];    // the four blocks: how far each counts, at the line below and the one above the pixel's brightness
vec4 told_by(int k, int l, int t) {
    if (side() != 16) return line_kept(g_from[k].xy, g_from[k].z + l, t);
    const uint a = uint(g_from[k].x) + kEach * uint(l) + 2u * uint(t);
    return vec4(unpackHalf2x16(s_mem[a]), unpackHalf2x16(s_mem[a + 1u]));
}
bool known_here(ivec2 ip, vec3 here) {
    if (g_line >= 0) return g_line > 0;
    g_line = s_told[own_block(ip)].z < 0.5 ? 0 : 1;
    if (g_line == 0) return false;
    const float me = dot(here, vec3(.2126, .7152, .0722));
    const vec2 f = (vec2(ip) + 0.5) / float(side()) - 0.5, t = fract(f);
    float sum = 0.0;
    for (int k = 0; k < 4; ++k) {
        const ivec2 o = ivec2(k & 1, k >> 1), block = clamp(ivec2(floor(f)) + o, ivec2(0), blocks() - 1), at = block - known_from();
        const int b = beside_way() * at.y + at.x;
        const vec4 told = s_told[b];
        g_from[k] = ivec3(int(kKnown), 0, 0); g_part[k] = vec2(0.0);
        if (side() == 16 ? s_line[b] >= uint(kLines) : told.z < 0.5) continue;
        const float u = clamp((me - told.x) * told.y, 0.0, told.z), i = min(floor(u), told.z - 1.0);
        g_from[k] = side() == 16 ? ivec3(int(kKnown + kEach * (s_line[b] + uint(i))), 0, 0) : ivec3(side() * block, int(i));
        const vec3 gap = mix(told_by(k, 0, 10).rgb, told_by(k, 1, 10).rgb, u - i) - here;
        const vec2 near = mix(1.0 - t, t, vec2(o));
        const float w = near.x * near.y * (exp(-dot(gap, gap) / 0.0016) + 0.02);
        g_part[k] = w * vec2(1.0 - (u - i), u - i); sum += w;
    }
    for (int k = 0; k < 4; ++k) g_part[k] /= max(sum, 1e-6);
    return true;
}
'''+s[b:]
d('''            const uint a = g_from[k] + kEach * uint(l);
            const float w = g_part[k][l];
            const vec4 k0 = kept_line(a), k1 = kept_line(a + 2u), k2 = kept_line(a + 4u), k3 = kept_line(a + 6u), k4 = kept_line(a + 8u), k5 = kept_line(a + 10u), k7 = kept_line(a + 14u);
            const vec3 l6 = kept_line(a + 12u).rgb;
''','''            const float w = g_part[k][l];
            const vec4 k0 = told_by(k, l, 0), k1 = told_by(k, l, 1), k2 = told_by(k, l, 2), k3 = told_by(k, l, 3), k4 = told_by(k, l, 4), k5 = told_by(k, l, 5), k7 = told_by(k, l, 7);
            const vec3 l6 = told_by(k, l, 6).rgb;
''')
d('''        const uint a = g_from[k >> 1] + kEach * uint(k & 1);
        const vec4 k8 = kept_line(a + 16u), k9 = kept_line(a + 18u);
''','''        const vec4 k8 = told_by(k >> 1, k & 1, 8), k9 = told_by(k >> 1, k & 1, 9);
''')
d("own += by * kept_line(a + 12u).a;","own += by * told_by(k >> 1, k & 1, 6).a;")
open(sys.argv[2],'w',encoding='utf-8').write(s)
