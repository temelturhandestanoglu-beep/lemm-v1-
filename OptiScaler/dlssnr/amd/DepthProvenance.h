#pragma once
#include <array>
#include <cstdint>

namespace Dx12SceneDepth
{
inline constexpr unsigned CaptureCount = 4;
struct RecordingStamp
{
    struct Writer { uint64_t capture = 0, selection = 0; };
    std::array<Writer, CaptureCount> writers {};
    bool known = false, predicate = false, inside = false, suspending = false, suspended = false;
    void Reset() { *this = {}; known = true; }
    void Predication(bool active) { predicate = active; }
    void BeginPass(bool suspends) { inside = true; suspending = suspends; }
    void EndPass() { inside = false; suspended = suspending; }
    bool Eligible() const { return known && !predicate && !inside && !suspended; }
    void Write(unsigned slot, uint64_t capture, uint64_t selection) { writers[slot] = {capture, selection}; }
    uint64_t Last(unsigned slot, uint64_t capture) const {
        const auto& last = writers[slot];
        return last.capture == capture ? last.selection : 0;
    }
};

// The book mutex protects this state. Overlapping native submissions have ambiguous physical ordering.
struct Freshness
{
    uint64_t ordinal = 0, latest = 0, accepted = 0;
    unsigned active = 0;
    void Reset() { latest = accepted = 0; }
    uint64_t Begin() {
        ++active;
        accepted = 0;
        const auto id = ++ordinal;
        latest = active == 1 ? id : 0;
        return id;
    }
    void End(uint64_t id, bool ok) {
        --active;
        if (id == latest && ok) accepted = id;
    }
    uint64_t Take() {
        const auto id = accepted;
        accepted = 0;
        return id;
    }
};
}
