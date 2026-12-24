#pragma once
// 2.1.19: lets the 32-bit game begin its next frame later, by time it would only have spent waiting (bridge.h, Present).
//
// With NR the graphics card is the slowest link. The game hands a frame over, goes on at once, has the next one ready after
// 1 to 3 ms and then waits at its Present for the answer to the frame before: 13 of 14 to 16 ms (World at War with XeFG and
// Call of Duty 2 with OpenFG, 24 December 2026), holding a finished frame made from mouse and keys it read before that wait.
// Held for most of that time before it goes on, it reads them that much later and still hands the frame over at the same
// moment. The host, NR and frame generation see no difference, nor does the frame rate.
//
// How long comes from measurement. `idle` is the time the game had nothing to do in a frame: what it waited for the answer and
// what it had been held. It is held for the idle time all but the three shortest of the last 64 frames had, less Spare. The
// hold grows slowly. A frame that comes late anyway (it did not have to wait for the answer) cuts it by a quarter at once.
//
// The card can use that time up unseen: it may not get to the game's drawing while it works on NR, and the copy of the game's
// frame is ready later then. The host has the frame before still in hand, which covers a few milliseconds of that (Slack).
// Beyond it the hold is cut, and that length is not tried again for a while.
//
// Times in microseconds. No Windows calls: tests/latency219.cpp runs it on a model of the whole chain.
#include <algorithm>
#include <array>
#include <cstdint>

namespace latency219
{
class Hold
{
  public:
    static constexpr int Window = 64, Shortest = 3;   // of the window, how many short ones are passed over
    static constexpr int64_t Spare = 2000;            // the game still waits this long for the answer
    static constexpr int64_t Begin = 8000, End = 6500; // idle time a hold needs to begin, and to go on
    static constexpr int64_t Rise = 50, Fall = 500;   // a frame
    static constexpr int64_t Late = 300;              // waited less than this for the answer: the frame came late
    static constexpr int64_t Longest = 30000;
    static constexpr int64_t MostSlack = 3500, SlackFrom = 6000;
    static constexpr int Bad = 20, TooBad = 60;       // one frame copied too late weighs as much as 20 good ones
    static constexpr int Again = 1200;                // frames until a length the card did not allow is tried again

    int64_t Length() const { return length; }
    void Reset() { *this = {}; }

    // One frame: how long the game waited for the answer to the one before, how long it then took to hand its own over, and
    // how long it had been held before it began it.
    void Frame(int64_t waited, int64_t handing, int64_t held)
    {
        waited = std::max<int64_t>(waited, 0);
        handing = std::max<int64_t>(handing, 0);
        held = std::max<int64_t>(held, 0);
        quickest = std::min(quickest, handing);
        idle[at] = int32_t(std::min<int64_t>(waited + held, INT32_MAX));
        at = (at + 1) % Window;
        seen = std::min(seen + 1, Window);
        ++since;
        if (held > Late && waited < Late)
            length = std::min(length, held - held / 4);
        if (seen < Window)
            return;
        auto sorted = idle;
        std::nth_element(sorted.begin(), sorted.begin() + Shortest, sorted.end());
        const int64_t usual = sorted[Shortest];
        const int64_t slack = std::clamp((usual - SlackFrom) / 2, int64_t(0), MostSlack);
        bad = std::max(bad - 1, 0) + (held > Late && handing - quickest > slack ? Bad : 0);
        if (bad >= TooBad)
        {
            ceiling = std::max<int64_t>(held - 1000, 0);
            length = std::min(length, ceiling);
            bad = since = 0;
        }
        else if (since > Again)
        {
            ceiling = std::min(ceiling + 500, Longest);
            since = 0;
        }
        const int64_t wanted = usual >= (length ? End : Begin) ? std::min(usual - Spare, ceiling) : 0;
        length = wanted > length ? std::min(wanted, length + Rise) : std::max(wanted, length - Fall);
    }

  private:
    std::array<int32_t, Window> idle {};
    int at = 0, seen = 0, bad = 0, since = 0;
    int64_t length = 0, quickest = INT32_MAX, ceiling = Longest;
};
} // namespace latency219
