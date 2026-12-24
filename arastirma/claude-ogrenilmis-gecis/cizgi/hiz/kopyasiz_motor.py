import sys
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''    Image il_put;   // (Sade alone: the network's input, apart from the frame Base keeps for the next one)
''','''    Image il_put;   // (Sade alone: the second pass's network input, apart from the frame)
    bool il_frame_kept = false;   // (Sade: the frame before lies in the proxy, not in a copy)
''')
d('''    m.history_reset = false;
    m.recreate = false;
    ColourFrame p;
''','''    m.history_reset = false;
    m.recreate = false;
    // Sade keeps the frame where it lies: last frame's becomes the kept one (Base), and what was kept before takes this one.
    if (m.il_frame_kept) std::swap(m.proxy, m.il_bcur ? m.il_base2 : m.il_base);
    m.il_frame_kept = false;
    ColourFrame p;
''')
d('''            // (the first pass's input is the frame as encoded, cut to 0..1: the HDR encoders never leave that range, nor does
            // an SDR frame of whole numbers)
''','''            // (the first pass's input is the frame as encoded, cut to 0..1: the HDR encoders never leave that range, nor does
            // an SDR frame of whole numbers. The frame itself is that input then, and stays in the proxy for the next one.)
''')
d('''                const Image& base = m.il_bcur ? m.il_base2 : m.il_base;
                const Image& base_prev = m.il_bcur ? m.il_base : m.il_base2;
''','''                const bool stays = sade && il_moved && in_range;   // (nothing written to Base: il_bcur is still last frame's)
                const Image& base = (m.il_bcur != 0u) != stays ? m.il_base2 : m.il_base;
                const Image& base_prev = (m.il_bcur != 0u) != stays ? m.il_base : m.il_base2;
''')
d('''                           (sade && il_moved && slot == 0u && in_range ? 8192u : 0u) |   // (il_put not needed: the input is the frame)
''','''                           (stays ? 8192u : 0u) |   // (the frame is the first pass's input itself, and is not copied)
''')
d('''                il(3u, slot, true); il_moved = true;
''','''                if (!sade || !in_range) il(3u, slot, true);
                il_moved = true;
''')
d('''                    ColourFrame in = il_input(), raw = n;
                    if (slot != 0u || !in_range) in.image = m.il_put.handle;
''','''                    ColourFrame in = p, raw = n;   // (the first pass's input: the frame)
                    if (slot != 0u || !in_range) in.image = m.il_put.handle;
''')
d('''                if (sade) std::swap(m.il_inc[0][slot], m.il_inc[1][slot]);   // (this frame's measurement, for the next frame to move)
''','''                if (sade) {
                    std::swap(m.il_inc[0][slot], m.il_inc[1][slot]);   // (this frame's measurement, for the next frame to move)
                    m.il_frame_kept = in_range;
                }
''')
open(p,'w',encoding='utf-8').write(s)
