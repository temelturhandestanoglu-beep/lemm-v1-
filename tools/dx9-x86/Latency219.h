#pragma once
// 2.1.19: lets the 32-bit game begin its next frame later, by time that frame would only have spent waiting (bridge.h, Present).
//
// With NR the graphics card is the slowest link, and a frame waits twice for it: in the game, finished, for the answer to the
// frame before (13 of 14 to 16 ms in World at War with XeFG and Call of Duty 2 with OpenFG, 24 December 2026), and in the host
// until the card is done with that frame. All of it is made from mouse and keys the game read before the first of the two waits.
//
// Begun later, a frame reads them later and still is there when the card can take it. The moment that counts is the one the card
// comes free, and the host tells it: with every answer, when the card was free for that frame (`freed`) and how long the frame had
// lain ready by then (`behind`). It comes round with NR's own beat, so the game's next frame is begun a set time (After) behind
// the last one told. How long comes from measurement: behind the moment before it, a frame could have begun as late as it did
// begin, plus what it waited for the answer, plus what it lay ready in the host. All but the shortest of the last 64 such times,
// less a reserve of a fifth of a frame for what comes unforeseen, is where the start moves to, a tenth of a millisecond a frame.
//
// Where the card runs out of work (the host did not have to wait at all) the reserve was not enough: the start moves back by one
// at once, and three such frames in a row end the hold for a while, for twice as long each time. A game that is slower than NR, or
// a host that waits for something else (vertical sync), never has a frame lying ready: there nothing is held at all. Nor above 83
// frames a second, where little is won and a reserve is soon used up.
//
// What it gives away: a stutter of the game longer than the reserve used to be hidden by the two waits and now is seen.
//
// Times in microseconds. No Windows calls: tests/latency219.cpp runs it on a model of the whole chain.
#include <algorithm>
#include <array>
#include <cstdint>

namespace latency219
{
class Start
{
  public:
    static constexpr int Window = 64;
    static constexpr int64_t Rise = 100, Fall = 500;                  // a frame
    static constexpr int64_t LeastReserve = 3000, MostReserve = 7000; // a fifth of a frame, within these
    static constexpr int64_t Empty = 300;                             // lay ready less than this: the card waited for it
    static constexpr int64_t Longest = 60000;                         // a hold
    static constexpr int64_t Shortest = 12000;                        // a frame, for it to be worth it
    static constexpr int Lost = 3, FirstRest = 300, LongestRest = 20000, Good = 2000; // frames

    // The game's next frame is begun this long after the moment last told; 0: at once.
    int64_t After() const { return after; }
    void Reset() { *this = {}; }

    // One frame, once its answer is here: how long after the moment told before it the game began it, how long the game then
    // waited for the answer to the one before, how long the frame lay ready in the host, the time since the last hand-over,
    // and whether the game had been held for it.
    void Frame(int64_t began, int64_t waited, int64_t behind, int64_t period, bool held)
    {
        period = std::clamp<int64_t>(period, 0, 200000);
        mean = mean ? mean + (period - mean) / 32 : period;
        const int64_t reserve = Reserve();
        const bool empty = behind < Empty;
        latest[at] = began + std::max<int64_t>(waited, 0) + (empty ? -reserve : behind);
        at = (at + 1) % Window;
        seen = std::min(seen + 1, Window);
        if (!empty)
            lost = 0;
        else if (held)
        {
            after = std::max<int64_t>(after - reserve, 0);
            if (++lost >= Lost)
            {
                after = at = seen = lost = good = 0;
                rest = pause;
                pause = std::min(2 * pause, LongestRest);
                return;
            }
        }
        if (held && ++good >= Good)
        {
            good = 0;
            pause = FirstRest;
        }
        if (rest)
        {
            --rest;
            return;
        }
        if (mean < Shortest)
            after = std::max<int64_t>(after - Fall, 0);
        if (seen < Window || mean < Shortest)
            return;
        auto sorted = latest;
        std::nth_element(sorted.begin(), sorted.begin() + 1, sorted.end());
        const int64_t wanted = sorted[1] - reserve;
        if (!after) // from where the game begins its frames by itself
            after = std::clamp<int64_t>(began, 0, std::max<int64_t>(wanted, 0));
        after = std::max<int64_t>(wanted > after ? std::min(wanted, after + Rise) : std::max(wanted, after - Fall), 0);
    }

  private:
    int64_t Reserve() const { return std::clamp(mean / 5, LeastReserve, MostReserve); }

    std::array<int64_t, Window> latest {};
    int64_t after = 0, mean = 0;
    int at = 0, seen = 0, lost = 0, good = 0, rest = 0, pause = FirstRest;
};
} // namespace latency219
