// Display-only gain for the upper half of the Fast 2 strength control.
// Both callers provide an immutable proxy for the duration of this dispatch.
float pair_detail(ivec2 ip, vec3 centre) {
    // Detect a local maximum or minimum on either axis. A flat area, smooth
    // ramp or single step is not a thin line. No history or frame phase here.
    const vec3 y = vec3(.2126, .7152, .0722);
    ivec2 hi = ivec2(pc.size) - 1;
    float c = dot(centre, y);
    vec2 a = vec2(dot(pair_source(max(ip - ivec2(1, 0), ivec2(0))), y),
                  dot(pair_source(max(ip - ivec2(0, 1), ivec2(0))), y));
    vec2 b = vec2(dot(pair_source(min(ip + ivec2(1, 0), hi)), y),
                  dot(pair_source(min(ip + ivec2(0, 1), hi)), y));
    vec2 ridge = max(c - max(a, b), min(a, b) - c);
    return 1.0 - smoothstep(.04, .16, max(ridge.x, ridge.y));
}

vec3 pair_boost(vec3 base, vec3 delta, float weight) {
    // The baseline is the very same 2.00 result. Keep the RGB direction,
    // leave headroom for FP16 rounding, and avoid deep shadow/highlight gain.
    float peak = max(abs(delta.r), max(abs(delta.g), abs(delta.b)));
    float luma = dot(base, vec3(.2126, .7152, .0722));
    float mid = smoothstep(.015, .095, luma) * (1.0 - smoothstep(.82, .985, luma));
    vec3 room = mix(base, vec3(1.0) - base, greaterThan(delta, vec3(0.0)));
    vec3 limit = mix(vec3(2.0), max(room - vec3(1.0 / 2048.0), vec3(0.0)) /
                     max(abs(delta), vec3(1e-6)), greaterThan(abs(delta), vec3(0.0)));
    float gain = min(.0195 / max(peak, 1e-6), .8 * min(limit.r, min(limit.g, limit.b)));
    return base + delta * (weight * mid * min(1.0, gain));
}
