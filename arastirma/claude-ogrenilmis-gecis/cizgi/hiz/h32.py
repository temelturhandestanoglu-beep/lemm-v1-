"""h32: h31f + iki bosa giden bellek islemi kalkti, yorumlar duzeltildi"""
R='/home/claude/leke/k/third_party/mochizuki/windows/shaders/renodx-fast/'
s=open(R+'h31f.comp',encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d("""        if (apart && !(same && pc.slot == 0u)) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
""","""        // (where little is to be trusted step 4 fills in, and writes the input again: well under 1, so that a group's mean of it, however rounded, is too)
        const bool again = pc.slot != 0u && trust < 0.5 && (pc.flags & 536870912u) != 0u;
        if (apart && !(same && pc.slot == 0u) && !again) imageStore(Put, ip, vec4(clamp(z, 0.0, 1.0), b.a));
""")
d("""        const vec4 frame = imageLoad(Proxy, ip), stood[2] = vec4[2](imageLoad(D0, ip), imageLoad(D1, ip));
""","""        const vec4 stood[2] = vec4[2](imageLoad(D0, ip), imageLoad(D1, ip));
        vec4 frame = vec4(0.0);
        if (pc.slot != 0u) frame = imageLoad(Proxy, ip);   // (the first pass's input holds no increment: nothing to write again)
""")
d("around (read_known's part) and its own pixel","around (find_known) and its own pixel")
d("(pc.flags & kSplit) != 0u; }   // (read_around ran)","(pc.flags & kSplit) != 0u; }   // (read_group ran)")
open(R+'h32.comp','w',encoding='utf-8').write(s)
