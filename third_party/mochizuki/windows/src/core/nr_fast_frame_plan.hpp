#pragma once
#include "nr_lemmy_fast.hpp"

namespace nr::lemmy_fast {
// A display-only identity for the exact controls observed by the runtime. Never
// used to decide GPU work. Hash individual fields, not padding in Settings.
inline uint64_t settings_key(const Settings& s) {
    uint64_t key = 14695981039346656037ull;
    const auto word = [&](uint32_t value) {
        for (unsigned i = 0; i < 4; ++i) { key ^= (value >> (i * 8)) & 255u; key *= 1099511628211ull; }
    };
    word(s.on); word(s.method); word(s.match); word(s.halo_limit);
    for (float value : {s.passes, s.edit_strength, s.fine, s.halo_guard, s.glow_guard}) {
        uint32_t bits; std::memcpy(&bits, &value, sizeof bits); word(bits);
    }
    if (s.method == kNeuralDetail) { uint32_t bits; std::memcpy(&bits, &s.detail_strength, sizeof bits); word(bits); }
    return key ? key : 1;
}
// A host keeps this value with its job. Capacity is for the selected runtime and
// this frame's input contract, never the global last-frame fast_applied status.
struct FramePlan {
    Settings requested;
    uint32_t requested_passes = 1;
    const void* runtime = nullptr;
    bool admitted = false;
    // Only the owning recorder writes these while holding its submit lock. The
    // GUI reads a separate locked session snapshot, never this job's fields.
    // They are telemetry only: admission and fallback never depend on them.
    mutable bool recording_seen = false, fast_recorded = false;

    void reset_recording() const { recording_seen = fast_recorded = false; }
    void note_recorded(bool applied) const {
        recording_seen = true;
        fast_recorded |= admitted && active(requested) && applied;
    }
    bool observed() const { return recording_seen; }
    bool recorded() const { return fast_recorded; }

    uint32_t real_passes() const { return admitted || single_result(requested) ? 1u : requested_passes; }
    Settings recording_settings() const {
        Settings s = requested;
        s.on = admitted;
        return s;
    }
    int applied_status(bool applied) const {
        return active(requested) ? (admitted && applied ? 1 : 2) : 0;
    }
    bool valid_for(const void* current, bool available) const {
        return current && runtime == current && (!admitted || available || single_result(requested));
    }
};
inline FramePlan plan(const Settings& requested, uint32_t passes, const void* runtime, bool available) {
    return {requested, std::max(passes, 1u), runtime, runtime && available && active(requested)};
}
// Reserve before admission: a missing Fast pipeline must not remove the first
// real pass needed by person protection on a fallback stack.
inline bool reserve_first(uint32_t requested_passes, bool wanted) {
    return wanted && requested_passes > 1;
}
} // namespace nr::lemmy_fast
