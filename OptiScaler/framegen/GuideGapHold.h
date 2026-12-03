#pragma once

#include <cstdint>

// Lemmylevni 1.1.7.3: a short run of frames whose guides were withheld (a late
// F5 decision or a cut while the GPU is behind, e.g. 4K) keeps the frame
// generation provider running. Each such frame is tagged with its own textures
// and an interpolation reset, so nothing is interpolated across it, and the
// provider is not switched Off and On again (each switch re-created XeMFG's
// flip metering or Streamline's flip queue and stalled Present 80-140 ms).
// A longer gap still takes the existing confirmed-Off path.
namespace Lemmylevni::GuideGapHold
{
class Tracker
{
  public:
    static constexpr unsigned MaxFrames = 12;
    static constexpr std::uint64_t MaxMs = 250;

    // A frame with usable guides ends the gap.
    void Usable()
    {
        _frames = 0;
        _since = 0;
        _exhausted = false;
    }

    // True when this withheld frame may still be presented with a reset.
    // Once the bound is crossed, the rest of the gap uses the Off path.
    bool Admit(std::uint64_t nowMs)
    {
        if (_exhausted)
            return false;
        if (_frames == 0)
            _since = nowMs;
        if (_frames >= MaxFrames || nowMs - _since > MaxMs)
        {
            _exhausted = true;
            return false;
        }
        ++_frames;
        return true;
    }

    unsigned Frames() const { return _frames; }
    bool Exhausted() const { return _exhausted; }

  private:
    unsigned _frames = 0;
    std::uint64_t _since = 0;
    bool _exhausted = false;
};
} // namespace Lemmylevni::GuideGapHold
