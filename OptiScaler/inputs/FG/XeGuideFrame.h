#pragma once
#include <cstdint>

// Streamline tags can straddle two render sizes while display resolution stays unchanged.
// Keep dimensions only, never retain a game-owned resource or command list.
namespace XeGuide
{
struct Size
{
    uint64_t w = 0;
    uint32_t h = 0;
    bool operator==(const Size&) const = default;
    bool Valid() const { return w && h; }
};

struct Frame
{
    Size depth, motion;
    bool separateDepth = false;
    bool reset = false;
    bool constants = false;
    float x = 0, y = 0;

    Size lastMatched {};

    // Losing one or both tags must not make the next stale pair look like a
    // fresh start. Keep dimensions only; the old buffers are never reused.
    Size Matched() const
    {
        if (!Complete())
            return lastMatched;
        return depth == motion ? motion : Size {};
    }
    void Begin(const Frame& previous)
    {
        *this = Frame {};
        lastMatched = previous.Matched();
    }

    bool Complete() const { return motion.Valid() && depth.Valid(); }

    // Compare effective views, not the size of a pooled UE allocation. When a
    // matching low-resolution pair changes, reject a stale half of that pair.
    bool Accept(bool velocity, Size view, bool separate, const Frame& previous) const
    {
        if (!view.Valid() || (velocity ? motion : depth).Valid())
            return false;
        const Size other = velocity ? depth : motion;
        const Size matched = previous.Matched();
        return !other.Valid() || other == view || separate || separateDepth || !matched.Valid() ||
               (other != matched && view != matched);
    }

    void Record(bool velocity, Size view, bool separate, const Frame& previous)
    {
        (velocity ? motion : depth) = view;
        separateDepth |= separate;
        if (Complete())
            reset = !previous.Complete() || previous.motion != motion || previous.depth != depth;
    }
};
} // namespace XeGuide
