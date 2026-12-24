"""yama_a1.py : derinliksiz oyunda figurun yerleri duvardan sayilmaz (2. adim): yer ile blogun kendi hareketi ayri ise"""
import sys
s=open('/home/claude/serit/il-asil.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:100]); s=s.replace(a,b)
d("struct Place { vec4 n; vec3 colour, was; float late, near; };","struct Place { vec4 n; vec3 colour, was; float late, near; vec2 flow; };")
d("struct Seen { vec3 colour, answer, into; float trust, near; vec4 a, b; };","""struct Seen { vec3 colour, answer, into; float trust, near; vec4 a, b; vec2 flow; };""")
d("    r.near = 0.0; if ((pc.flags & 2147483648u) != 0u) r.near = imageLoad(DepthCur, c).r;\n","    r.near = 0.0; r.flow = vec2(0.0); if ((pc.flags & 2147483648u) != 0u) r.near = imageLoad(DepthCur, c).r; else r.flow = flow_there(c);\n")
d("    q.near = r.near;\n","    q.near = r.near; q.flow = r.flow;\n")
d("        s_mem[at + 6u] = floatBitsToUint(q.near); s_mem","        s_mem[at + 6u] = (pc.flags & 2147483648u) != 0u ? floatBitsToUint(q.near) : packHalf2x16(q.flow); s_mem")
d("q.near = uintBitsToFloat(s_mem[at + 6u]);","q.near = uintBitsToFloat(s_mem[at + 6u]); q.flow = unpackHalf2x16(s_mem[at + 6u]);")
d("                if (!depth || q.near <= 1.12 * mine) weigh(","                if (depth ? q.near <= 1.12 * mine : with_it(q.flow)) weigh(")
d("if (q.n.a >= 0.5 && q.late < 0.5 && (!depth || q.near <= 1.12 * mine)) weigh(","if (q.n.a >= 0.5 && q.late < 0.5 && (depth ? q.near <= 1.12 * mine : with_it(q.flow))) weigh(")
d("        if (depth && q.near > 1.12 * mine) continue;\n        const vec3 gap","        if (depth ? q.near > 1.12 * mine : !with_it(q.flow)) continue;\n        const vec3 gap")
# rings
d("// The like-coloured places on two rings around, 18 and 30 pixels off",'''vec2 g_flow = vec2(0.0);   // (without depth: how the block's place just uncovered moves)
vec2 flow_there(ivec2 c) {
    const vec2 v = texelFetch(Motion, ivec2(pc.mbase + min(uvec2((vec2(c) + 0.5) * vec2(pc.mgrid) / vec2(pc.size)), pc.mgrid - 1u)), 0).xy * pc.mscale;
    return valid_move(v) ? v : vec2(0.0);
}
// (a figure and the wall behind it move apart; what does not move as this place does is not the wall it belongs to)
bool with_it(vec2 v) { const vec2 e = v - g_flow; const float far = max(1.0, 0.5 * length(g_flow)); return dot(e, e) <= far * far; }
''' + "// The like-coloured places on two rings around, 18 and 30 pixels off")
d("            const vec3 colour = e[i], n = a[i] - (pc.slot == 0u ? clamp(colour, 0.0, 1.0) : z[i]), d = colour - here, was = o[i];\n","            if (STEP == 2u && (pc.flags & 2147483648u) == 0u && !with_it(flow_there(clamp(ip + kRing[k + i], ivec2(0), last)))) continue;\n            const vec3 colour = e[i], n = a[i] - (pc.slot == 0u ? clamp(colour, 0.0, 1.0) : z[i]), d = colour - here, was = o[i];\n")
# blogun hareketi: yeni acilan pikselleri agirlikli
d("        vec4 sum = vec4(0.0), by = vec4(0.0);    // (the colour and the nearness; both by brightness)\n","        vec4 sum = vec4(0.0), by = vec4(0.0);    // (the colour and the nearness; both by brightness)\n        vec3 flow = vec3(0.0);\n")
d("            [[unroll]] for (int i = 0; i < 16; ++i) {\n                const float l = dot(q[i].rgb, Y);\n","""            if (!depth) [[unroll]] for (int i = 1; i < 16; i += 4) {
                const ivec2 c = min(from + ivec2((k + i) % wide_, (k + i) / wide_), last);
                const float w = 1e-3 + max(imageLoad(D0, c).a, imageLoad(D1, c).a);
                flow += w * vec3(flow_there(c), 1.0);
            }
            [[unroll]] for (int i = 0; i < 16; ++i) {
                const float l = dot(q[i].rgb, Y);
""")
d("        for (int k = 0; k < 4; ++k) { s_mem[12u * li + uint(k)] = floatBitsToUint(lohi[k]);","        for (int k = 0; k < 3; ++k) s_mem[3072u + 3u * li + uint(k)] = floatBitsToUint(flow[k]);\n        for (int k = 0; k < 4; ++k) { s_mem[12u * li + uint(k)] = floatBitsToUint(lohi[k]);")
d("            for (uint q = 0u; q < 4u; ++q) {\n                const uint at = 12u * (4u * li + q);\n","            vec3 flow = vec3(0.0);\n            for (uint q = 0u; q < 4u; ++q) {\n                const uint at = 12u * (4u * li + q);\n                for (int k = 0; k < 3; ++k) flow[k] += uintBitsToFloat(s_mem[3072u + 3u * (4u * li + q) + uint(k)]);\n")
d("            s_mem[at + 8u] = floatBitsToUint(told.x); s_mem[at + 9u] = floatBitsToUint(1.0 / told.y);\n","            s_mem[at + 8u] = floatBitsToUint(told.x); s_mem[at + 9u] = floatBitsToUint(1.0 / told.y);\n            flow.xy /= max(flow.z, 1e-6); s_mem[at + 10u] = floatBitsToUint(flow.x); s_mem[at + 11u] = floatBitsToUint(flow.y);\n")
d("        Known r;\n        walls(","        g_flow = vec2(uintBitsToFloat(s_mem[at + 10u]), uintBitsToFloat(s_mem[at + 11u]));\n        Known r;\n        walls(")
open('/home/claude/serit/il-a1.comp','w',encoding='utf-8').write(s); print('yazildi')
