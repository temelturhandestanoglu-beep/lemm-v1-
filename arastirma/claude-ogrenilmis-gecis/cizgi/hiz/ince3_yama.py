"""ince3_yama.py KAYNAK(h17) CIKTI(h18) : piramidin 4. kati 16x16 grubun tamami guvenilir mi soyler (kesme sayesinde kesin): 4. adim bosuna okumaz, 1. adim guveni yalniz gerekli grupta okur"""
import sys
s=open(sys.argv[1],encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''    if (l == 3u && a < 1.0) atomicOr(s_flag[0], 1u);   // (not all of the group is)
''','''    if (l == 3u && a < 1.0) atomicOr(s_flag[0], 1u);   // (not all of the group is)
    if (l == 4u && a < 1.0) atomicOr(s_flag[1], 1u);   // (nor all of it and 16 pixels around: the levels are cut, never rounded up to 1)
''')
d('''    const vec4 now = vec4(measured(c, colour), clamp(imageLoad(Trust, c).r, 0.0, 1.0)), was = pair_at(1u - pc.slot, c);
''','''    const vec4 now = vec4(measured(c, colour), s_flag[1] == 0u ? 1.0 : clamp(imageLoad(Trust, c).r, 0.0, 1.0)), was = pair_at(1u - pc.slot, c);
''')
d('''    if (gl_LocalInvocationIndex == 0u) s_flag[0] = 0u;
    if (joins) { read_told(); read_usable(L6, 6u); }
    barrier();
    if (joins) { read_usable(L3, 3u); read_usable(L4, 4u); read_around(); read_known(); }
''','''    if (gl_LocalInvocationIndex < 2u) s_flag[gl_LocalInvocationIndex] = 0u;
    barrier();
    if (joins) { read_told(); read_usable(L3, 3u); read_usable(L4, 4u); read_usable(L6, 6u); }
    barrier();
    if (joins) { read_around(); read_known(); }
''')
d('''    if (gl_LocalInvocationIndex == 0u) s_flag[0] = 0u;
    barrier();
    if (live && imageLoad(Trust, ip).r < 1.0) atomicOr(s_flag[0], 1u);
    barrier();
    if (s_flag[0] != 0u) read_levels();
    barrier();
    if (live && s_flag[0] != 0u) body(uvec2(ip));
''','''    // (a group is one place of level 4, whose alpha is 1 only where all of its increments are used: the levels are cut, never rounded up)
    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0;
    if (holes) read_levels();
    barrier();
    if (live && holes) body(uvec2(ip));
''')
d('''    q.n = vec4(measured(c, q.colour), clamp(imageLoad(Trust, c).r, 0.0, 1.0));
    const vec4 own = pair_at(pc.slot, c), other = pair_at(1u - pc.slot, c);
    q.was = other.rgb;
    q.late = other.a > own.a ? joined_late(own.a, other.a, usable_there(c)) : own.a;
''','''    q.n = halves(vec4(measured(c, q.colour), clamp(imageLoad(Trust, c).r, 0.0, 1.0)));   // (as the group keeps them)
    const vec4 own = pair_at(pc.slot, c), other = pair_at(1u - pc.slot, c);
    q.was = other.rgb;
    q.late = halves(vec4(other.a > own.a ? joined_late(own.a, other.a, usable_there(c)) : own.a)).x;
''')
d('''// This frame's measurement at a place of this colour:''','''// (rounded as the group's memory rounds them; `none` is 0, which the compiler cannot know: it would take the rounding out)
vec4 halves(vec4 v) { const uint none = pc.n ^ 2u; return vec4(unpackHalf2x16(packHalf2x16(v.rg) ^ none), unpackHalf2x16(packHalf2x16(v.ba) ^ none)); }
// This frame's measurement at a place of this colour:''')
open(sys.argv[2],'w',encoding='utf-8').write(s)
