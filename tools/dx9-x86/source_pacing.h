#pragma once

namespace dx9wire
{
// This reports the host's timing producer, not the game's input/simulation.
// The first frame of a new stage waits for a validated Ack. Thereafter the
// configured pipeline owns scheduling: host timing must not serialize all NR/FG
// work with the game's next frame. The previous Ack still drains before capture.
class SourcePacing
{
    bool known = false, running = false;

  public:
    void Reset() { known = running = false; }
    void Observe(bool sourcePacing)
    {
        running = sourcePacing;
        known = true;
    }
    bool WaitForCurrentFrame(bool configuredPipelined) const
    {
        return !configuredPipelined || !known;
    }
    bool Running() const { return running; }
};
} // namespace dx9wire
