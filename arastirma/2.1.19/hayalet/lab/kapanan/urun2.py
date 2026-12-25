"""urun2.py GIRDI CIKTI : k2'nin urun hali. Butun degisiklikler LEMMY_SADE_GHOST icinde: secenek kapaliyken program bayt bayt ayni kalir."""
import sys
t=open(sys.argv[1],encoding='utf8').read()
def r(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a[:120]); t=t.replace(a,b)
# ---- adim 4'un grubu, adim 6'nin toplami
r("""#ifdef LEMMY_SADE_GHOST
const int kRings = 24;   // (like-coloured places step 4 looks at, 18, 30 and 60 pixels off; 0: the pyramid alone, as LEMMY_SADE)
#endif
void fill_group(ivec2 ip, bool live) {
    // (a group is one place of level 4, whose alpha is 1 only where all of its increments are used: the levels are cut, never rounded up)
    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0;
""","""#ifdef LEMMY_SADE_GHOST
const int kRings = 24;   // (like-coloured places step 4 looks at, 18, 30 and 60 pixels off; 0: the pyramid alone, as LEMMY_SADE)
// What is put in place of the network's history on ground just uncovered is a guess: NR's change there is taken from around. It
// holds where NR does one and the same to all that lies around, a plain wall or cloth. Elsewhere (a mosaic, a lit strip, bricks)
// it left more of a trail than the history it replaced, so there that history stays, to the bit. Step 0 asks one of four of the
// pixels just uncovered and leaves two counts for each 8 x 8 block beside StableCur's flags (g: all around even, b: asked); step 6
// adds them up over 128 x 128, at the first block's place; step 4 goes by the regions around.
ivec2 block_rows() { return (ivec2(pc.size) + 7) / 8; }
void even_last() {
    const uint li = gl_LocalInvocationIndex;
    const ivec2 row = block_rows(), l = ivec2(gl_LocalInvocationID.xy), first = 64 * ivec2(gl_WorkGroupID.xy), at = first + 16 * ivec2(li & 3u, li >> 2);
    barrier();
    if (li < 32u) s_flag[li] = 0u;
    barrier();
    vec2 n = vec2(0.0);
    for (int k = 0; k < 16; ++k) {
        const ivec2 c = first + 4 * l + ivec2(k & 3, k >> 2);
        if (all(lessThan(c, row))) n += imageLoad(StableCur, c + ivec2(row.x, 0)).gb;
    }
    const uint one = uint(l.y >> 2) * 4u + uint(l.x >> 2);
    atomicAdd(s_flag[one], uint(16.0 * n.x + 0.5)); atomicAdd(s_flag[16u + one], uint(16.0 * n.y + 0.5));
    barrier();
    if (li < 16u && all(lessThan(at, row)))
        imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, float(s_flag[li]) / 16.0, float(s_flag[16u + li]) / 16.0, imageLoad(StableCur, at + ivec2(row.x, 0)).a));
}
float even_here(ivec2 ip) {   // (each region counts the less the farther it lies: no edge anywhere)
    const ivec2 row = block_rows(), many = (row + 15) / 16;
    const vec2 at = (vec2(ip) + 0.5) / 128.0 - 0.5;
    vec2 n = vec2(0.0);
    for (int k = 0; k < 16; ++k) {
        const ivec2 r = ivec2(floor(at)) - 1 + ivec2(k & 3, k >> 2);
        if (any(lessThan(r, ivec2(0))) || any(greaterThanEqual(r, many))) continue;
        const vec2 d = max(1.0 - 0.5 * abs(vec2(r) - at), vec2(0.0));
        n += d.x * d.y * imageLoad(StableCur, 16 * r + ivec2(row.x, 0)).gb;
    }
    return smoothstep(0.55, 0.7, n.x / max(n.y, 1e-3));
}
#endif
void fill_group(ivec2 ip, bool live) {
    // (a group is one place of level 4, whose alpha is 1 only where all of its increments are used: the levels are cut, never rounded up)
#ifdef LEMMY_SADE_GHOST
    const uint li = gl_LocalInvocationIndex;   // (or something of it was asked for the network's history)
    if (li < 4u) {
        const ivec2 at = 2 * ivec2(gl_WorkGroupID.xy) + ivec2(li & 1u, li >> 1);
        s_flag[li] = all(lessThan(at, block_rows())) && imageLoad(StableCur, at + ivec2(block_rows().x, 0)).b > 0.0 ? 1u : 0u;
    }
    barrier();
    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0 || (s_flag[0] | s_flag[1] | s_flag[2] | s_flag[3]) != 0u;
#else
    const bool holes = texelFetch(L4, ivec2(gl_WorkGroupID.xy), 0).a < 1.0;
#endif
""")
# ---- cevrenin dengesi
r("""            if (share > 0.25 && share < 4.0) return true;
            break;
        }
    }
    return false;
}
#endif
""","""            if (share > 0.25 && share < 4.0) return true;
            break;
        }
    }
    return false;
}
// Has NR done one and the same to all that lies around on the surface moving by v? Last frame's increments, 24 places seen then as now.
float even(ivec2 ip, vec2 v) {
    vec3 all_ = vec3(0.0);   // (how many, their change, its square)
    for (int k = 0; k < 24; ++k) {
        const ivec2 c = ip + (k < 16 ? kRing[k] : 2 * kRing[k - 8]), from = ivec2(floor(vec2(c) + 0.5 + v));
        if (any(lessThan(min(c, from), ivec2(0))) || any(greaterThanEqual(max(c, from), ivec2(pc.size)))) continue;
        if (distance(goes(vec2(c) + 0.5), v) >= 1.0 + 0.05 * length(v)) continue;   // (it moves otherwise: another thing)
        const vec3 now = (pc.flags & 268435456u) != 0u ? imageLoad(Proxy, c).rgb : imageLoad(Base, c).rgb, off = abs(now - texelFetch(BasePrev, from, 0).rgb);
        if (max(off.r, max(off.g, off.b)) > 0.12) continue;   // (hidden a frame ago as well)
        const float d = dot(texelFetch(S0, from, 0).rgb + texelFetch(S1, from, 0).rgb, vec3(0.2126, 0.7152, 0.0722));
        all_ += (k < 16 ? 1.0 : 0.5) * vec3(1.0, d, d * d);
    }
    if (all_.x < 2.0) return 0.0;
    const float mean = all_.y / all_.x;
    return 1.0 - smoothstep(2.0 / 255.0, 3.0 / 255.0, sqrt(max(all_.z / all_.x - mean * mean, 0.0)));
}
#endif
""")
# ---- adim 0'in cercevesi
r("""        if (li < 4u) s_flag[li] = 0u;
""","""#ifdef LEMMY_SADE_GHOST
        if (li < 12u) s_flag[li] = 0u;   // (lately uncovered, asked, even among them: four blocks each)
#else
        if (li < 4u) s_flag[li] = 0u;
#endif
""")
r("""            if (li < 4u && all(lessThan(at, row))) imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, 0.0, 0.0, float(s_flag[li])));
""","""#ifdef LEMMY_SADE_GHOST
            if (li < 4u && all(lessThan(at, row))) imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, float(s_flag[8u + li]) / 16.0, float(s_flag[4u + li]) / 16.0, float(s_flag[li])));
#else
            if (li < 4u && all(lessThan(at, row))) imageStore(StableCur, at + ivec2(row.x, 0), vec4(0.0, 0.0, 0.0, float(s_flag[li])));
#endif
""")
r("""    if (kStep == 6u) { pyramid_last(); return; }
""","""#ifdef LEMMY_SADE_GHOST
    if (kStep == 6u) { pyramid_last(); even_last(); return; }
#else
    if (kStep == 6u) { pyramid_last(); return; }
#endif
""")
# ---- adim 4
r("""        if (trust >= 1.0) return;   // (all used: mode 0's input and increments stand)
""","""#ifdef LEMMY_SADE_GHOST
        // (asked, as step 0 left it: alpha is how much of the history here stays, and 2 for each seventh of what was in place then)
        vec4 had = imageLoad(Hist, ip);
        if (had.a != 1.0) {
            const float share = even_here(ip), still = floor(0.5 * had.a) / 7.0, keeps = had.a - 2.0 * floor(0.5 * had.a);
            if (share > 0.0 && still > 0.0) {
                const vec3 base = texelFetch(BasePrev, ip, 0).rgb, one = texelFetch(S0, ip, 0).rgb;
                vec3 was = had_of(base, one, texelFetch(S1, ip, 0).rgb);
                if (pc.slot != 0u && (pc.flags & 2048u) != 0u) was += post(0u, base, base + one) - base - one;
                had.rgb = mix(had.rgb, clamp(was, 0.0, 1.0), still * share);
            }
            had.a = 1.0 - share * (1.0 - keeps);
            if (had.a == 1.0) imageStore(Hist, ip, had);
        }
        if (trust >= 1.0 && had.a == 1.0) return;   // (all used: mode 0's input and increments stand)
#else
        if (trust >= 1.0) return;   // (all used: mode 0's input and increments stand)
#endif
""")
r("""        const vec4 had = imageLoad(Hist, ip);
        if (had.a < 1.0) {   // (just uncovered""","""        if (had.a < 1.0) {   // (just uncovered""")
r("""            if (i == 0u) imageStore(D0, ip, vec4(v, old.a)); else imageStore(D1, ip, vec4(v, old.a));
""","""#ifdef LEMMY_SADE_GHOST
            if (trust < 1.0) { if (i == 0u) imageStore(D0, ip, vec4(v, old.a)); else imageStore(D1, ip, vec4(v, old.a)); }
#else
            if (i == 0u) imageStore(D0, ip, vec4(v, old.a)); else imageStore(D1, ip, vec4(v, old.a));
#endif
""")
r("""        if (pc.slot != 0u) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), frame.a));   // (the first pass's holds no increment)
#ifdef LEMMY_SADE_GHOST
""","""#ifdef LEMMY_SADE_GHOST
        if (pc.slot != 0u && trust < 1.0) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), frame.a));   // (the first pass's holds no increment)
#else
        if (pc.slot != 0u) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), frame.a));   // (the first pass's holds no increment)
#endif
#ifdef LEMMY_SADE_GHOST
""")
# ---- adim 0, sorulan piksel
r("""            // read by them. But on ground just uncovered they lead to what stood in front, and the network's answer would hold
            // that thing's shape for some frames. What was in place then stays, if it fits (stay), else step 4 puts the frame
            // itself with the increments around in (alpha: how much of this stays). The colours alone do not say where: they take
            // a fine moving pattern for uncovered ground.
            float still = 0.0, keeps = 1.0;
            if ((looks < 1.0 || stay > 0.0) && inside && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                still = stay; keeps = smoothstep(0.5, 1.0, looks);
            }
            if (still > 0.0) had = mix(had, had_here(), still);
            if (pc.slot != 0u && (pc.flags & 2048u) != 0u) {   // (the first pass's grade; of one sample, bilinear)
                const vec3 from = mix(pq, g_prev, still), plain = from + mix(w, g_stood[0].rgb, still);
                had += post(0u, from, plain) - plain;
            }
""","""            // read by them. But on ground just uncovered they lead to what stood in front, and the network's answer would hold
            // that thing's shape for some frames. Step 4 puts what was in place then (stay), or the frame itself with the
            // increments around, where NR's change around is even; this only leaves in alpha how much of either (see there). The
            // colours alone do not say where: they take a fine moving pattern for uncovered ground. And where what was seen there
            // hardly differs from this there is nothing to leave behind, and nothing to ask.
            float keeps = 1.0;
            const vec3 lw = vec3(0.2126, 0.7152, 0.0722), unlike = pq - b.rgb, off = abs(vec3((was - own) / 9.0) + unlike - dot(unlike, lw));
            const float far = smoothstep(10.0 / 255.0, 20.0 / 255.0, max(off.r, max(off.g, off.b)));
            if ((looks < 1.0 || stay > 0.0) && inside && far > 0.0 && abs(own - was) > 0.09 && hidden(vec2(ip) + 0.5, q, was, own)) {
                keeps = 1.0 - far * (1.0 - smoothstep(0.5, 1.0, looks)) + 2.0 * floor(7.0 * far * stay + 0.5);
                if (((ip.x | ip.y) & 1) == 0) {
                    const uint k = 4u + 2u * (gl_LocalInvocationID.y >> 3) + (gl_LocalInvocationID.x >> 3);
                    atomicAdd(s_flag[k], 16u); atomicAdd(s_flag[k + 4u], uint(16.0 * even(ip, q - vec2(ip) - 0.5) + 0.5));
                }
            }
            if (pc.slot != 0u && (pc.flags & 2048u) != 0u) {   // (the first pass's grade; of one sample, bilinear)
                const vec3 plain = pq + w;
                had += post(0u, pq, plain) - plain;
            }
""")
open(sys.argv[2],'w',encoding='utf8').write(t)
