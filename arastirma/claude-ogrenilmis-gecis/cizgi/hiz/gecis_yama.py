"""gecis_yama.py KAYNAK(h18) CIKTI(h19) : oturmus duvarin degeri pikselin cevresindeki dort obekten, obek sinirinda sicramadan okunur; her deger, dayandigi yer kadar sayilir"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("kStep == 1u ? 7152u","kStep == 1u ? 7954u")
# 2. adim: her satirin kendi rengi de saklanir
d('''        const vec4 all[10] = vec4[10](''','''        const vec4 all[11] = vec4[11](''')
d(''', r.beside, r.ring_was, r.ring_now);
        for (int t = 0; t < 10; ++t) imageStore''',''', r.beside, r.ring_was, r.ring_now, here);
        for (int t = 0; t < 11; ++t) imageStore''')
a=s.index("// Step 1: what step 2 worked out for the group's one block, or its 2 x 2,"); b=s.index("#else\n#endif\n#ifdef LEMMY_SADE\n// Step 4's pull() for both passes at once.",a)
s=s[:a]+'''// Step 1: what step 2 worked out for the group's one block, or its 2 x 2, and for those around them, read once for all of its pixels.
// A pixel takes it from the four blocks whose middles lie around it, so that nothing jumps where one block ends and the next begins:
// from each at the pixel's own brightness, and less the farther the colour it was worked out for is from the pixel's.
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
// The group's own blocks first, then those beside, then the corners: should there not be room for all, a corner is left out.
void read_known() {
    const int n = beside_way(), li = int(gl_LocalInvocationIndex), last = int(pc.size.x) - 1;
    if (li < n * n) s_line[li] = uint(kLines);
    bool needed = false;
    for (int b = 0; b < each_way() * each_way(); ++b)
        needed = needed || s_told[own_block(min(ivec2(gl_WorkGroupID.xy * 16u) + side() * ivec2(b % each_way(), b / each_way()), ivec2(pc.size) - 1))].z >= 0.5;
    if (!needed) return;
    int total = 0;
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
}
int g_line = -1;   // (-1: not looked up yet)
uint g_from[4];
vec2 g_part[4];    // the four blocks: how far each counts, at the line below and the one above the pixel's brightness
vec4 kept_line(uint a) { return vec4(unpackHalf2x16(s_mem[a]), unpackHalf2x16(s_mem[a + 1u])); }
bool known_here(ivec2 ip, vec3 here) {
    if (g_line >= 0) return g_line > 0;
    g_line = s_told[own_block(ip)].z < 0.5 ? 0 : 1;
    if (g_line == 0) return false;
    const float me = dot(here, vec3(.2126, .7152, .0722));
    const vec2 f = (vec2(ip) + 0.5) / float(side()) - 0.5, t = fract(f);
    float sum = 0.0;
    for (int k = 0; k < 4; ++k) {
        const ivec2 o = ivec2(k & 1, k >> 1), at = clamp(ivec2(floor(f)) + o, ivec2(0), blocks() - 1) - known_from();
        const int b = beside_way() * at.y + at.x;
        const vec4 told = s_told[b];
        g_from[k] = kKnown; g_part[k] = vec2(0.0);
        if (s_line[b] >= uint(kLines)) continue;
        const float u = clamp((me - told.x) * told.y, 0.0, told.z), i = min(floor(u), told.z - 1.0);
        g_from[k] = kKnown + kEach * (s_line[b] + uint(i));
        const vec3 gap = mix(kept_line(g_from[k] + 20u).rgb, kept_line(g_from[k] + kEach + 20u).rgb, u - i) - here;
        const vec2 near = mix(1.0 - t, t, vec2(o));
        const float w = near.x * near.y * (exp(-dot(gap, gap) / 0.0016) + 0.02);
        g_part[k] = w * vec2(1.0 - (u - i), u - i); sum += w;
    }
    for (int k = 0; k < 4; ++k) g_part[k] /= max(sum, 1e-6);
    return true;
}
// Each value counts by what it was worked out from: the settled wall by how much of it was found, a line by its places, a ring by its weight.
vec4 known_at(int t) {
    vec4 all = vec4(0.0), by = vec4(1e-7);
    for (int k = 0; k < 8; ++k) {
        const float w = g_part[k >> 1][k & 1];
        if (w < 0.002) continue;
        const uint a = g_from[k >> 1] + kEach * uint(k & 1);
        const vec4 v = kept_line(a + 2u * uint(t));
        vec2 c = vec2(1.0);   // (for the colour, for the fourth)
        if (t == 0) c = vec2(kept_line(a + 2u).a, kept_line(a + 10u).a);
        else if (t == 1) c.x = v.a;
        else if (t == 2) c = vec2(kept_line(a + 8u).x, kept_line(a + 2u).a);
        else if (t == 3) c.x = kept_line(a + 8u).y;
        else if (t == 5 || t == 7 || t == 8) c.x = v.a;
        else if (t == 6) c = vec2(kept_line(a + 10u).a, kept_line(a + 16u).a);
        else if (t == 9) c = kept_line(a + 16u).aa;
        const vec4 wc = w * c.xxxy;
        all += wc * v; by += wc;
    }
    return all / by;
}
'''+s[b:]
d("bool known_here(ivec2 ip, float me);","bool known_here(ivec2 ip, vec3 here);")
d("known_here(ip, dot(here, vec3(.2126, .7152, .0722)))","known_here(ip, here)")
d("!known_here(ip, dot(b.rgb, Y))","!known_here(ip, b.rgb)")
open(sys.argv[2],'w',encoding='utf-8').write(s)
