#pragma once
// 2.1.19: lets the 32-bit game begin its next frame later, by time that frame would only have spent waiting (bridge.h, Present).
//
// With NR the graphics card is the slowest link, and a frame waits twice for it: in the game, finished, for the answer to the
// frame before (13 of 14 to 16 ms in World at War with XeFG and Call of Duty 2 with OpenFG, 24 December 2026), and in the host
// until the card is done with that frame. All of it is made from mouse and keys the game read before the first of the two waits.
//
// Begun later, a frame reads them later and still is there when the card can take it. The game is held after its Present until
// the card has really begun with the frame just handed over (the host writes that moment down as it comes, dx9wire::Beat), and a
// set time (After) beyond it. So beside every NR the card draws one frame of the game, begun after that NR did and done before
// it ends. Frame generation, which runs between one NR and the next, then never stands behind the game's drawing; a card that
// stumbles holds the start back by as much; and a loading screen leaves nothing behind that no longer fits.
// (Reckoned from the last answer, two beats back, as this was at first, the start of a game that draws for long fell now before
// that moment and now after it: a frame came late and the next one early, on and on.)
//
// How long After is comes from measurement: behind the beat before it, a frame could have begun as late as it did begin, plus
// what it waited for the answer, plus what it lay ready in the host. All but the shortest of the last 64 such times, less a
// reserve of a fifth of a frame for what comes unforeseen, is where the start moves to, a tenth of a millisecond a frame. Where
// that leaves nothing, the game draws or thinks for as long as NR runs, and it is not held at all.
//
// Before the first hold the room is tried, since a game that waits for the answer hides how long the card still draws for it: the
// game is let go a little later from frame to frame (Early), up to somewhat more than the reserve. Where the frame then has to be
// waited for beyond the answer, the card was still drawing: there is no room, and nothing was lost by asking.
//
// Where the card runs out of work (the host did not have to wait) the reserve was not enough: the start moves back by one at
// once, all the way with the next such frame, and a third ends the hold for a while, for twice as long each time. A first held
// frame that comes too late ends it too. A game that is slower than NR, or a host that waits for something else (vertical sync),
// never has a frame lying ready: there nothing is held. Nor above 83 frames a second, where little is won and a reserve is soon
// used up.
//
// What it gives away: a stutter of the game longer than the reserve used to be hidden by the two waits and now is seen. And where
// the hold begins or ends, the game's clock makes one step that is longer or shorter than the others.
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
    static constexpr int64_t Tight = 500;                             // held at the beat itself, and no more than this to spare
    static constexpr int64_t Longest = 100000;                        // a hold
    static constexpr int64_t Shortest = 12000;                        // a frame, for it to be worth it
    static constexpr int64_t Pause = 250000;                          // between two frames: a loading screen, not a frame
    static constexpr int Lost = 3, FirstRest = 300, LongestRest = 20000, Good = 2000; // frames
    // A trial that found no room, or a hold that ended before it had held for this long: the next one waits a minute at 60 frames
    // a second.
    static constexpr int Proof = 600, Doubt = 3600;
    // Trying the room: this much later from frame to frame, up to this much more than the reserve, and so for this many frames.
    // Reading that takes this much longer than it did, so many times in a row: the card was still drawing.
    static constexpr int64_t Step = 200, Beyond = 1500, Longer = 1000;
    static constexpr int Tries = 16, Shown = 4;

    // Whether the game's next frame is held, and then how long beyond the moment the card begins with the one handed over.
    bool Held() const { return holding; }
    int64_t After() const { return after; }
    // Where it is not: how long after the hand-over the game is let go.
    int64_t Early() const { return early; }
    void Reset() { *this = {}; }

    // What was measured says nothing about what comes: a pause, or a frame the host tells nothing of. A rest goes on.
    void Gap()
    {
        holding = false;
        after = early = at = seen = lost = proven = tries = shown = 0;
    }
    // The card did not begin with the frame within the longest hold.
    void Miss() { Drop("timeout"); }

    // Passive diagnostics only. A gap clears the window, but not the cooldown.
    int Remaining() const { return rest; }
    const char* Reason() const
    {
        if (rest)
            return dropped;
        if (holding)
            return "held";
        if (early)
            return "probe";
        if (mean && mean < Shortest)
            return "fast";
        return seen < Window ? "window" : "room";
    }

    // One frame, once its answer is here. could: how long after the beat before it the game could have begun it; behind: how
    // long it lay ready in the host; reading: from the answer to the frame before until it was handed over, which is how long
    // the card still drew it and the copy took; period: the time since the last hand-over; held: the After it was begun by,
    // less than 0 for one that was not held to a beat.
    void Frame(int64_t could, int64_t behind, int64_t reading, int64_t period, int64_t held)
    {
        period = std::clamp<int64_t>(period, 0, 200000);
        mean = mean ? mean + (period - mean) / 32 : period;
        const int64_t reserve = std::clamp(mean / 5, LeastReserve, MostReserve);
        const bool empty = behind < Empty;
        latest[at] = !empty ? could : held < 0 ? 0 : could - reserve;
        readings[at] = reading;
        at = (at + 1) % Window;
        seen = std::min(seen + 1, Window);
        if (!empty)
            lost = 0;
        else if (holding && held >= 0)
        {
            // (the frame after this one was begun by the same time already)
            after = ++lost > 1 ? 0 : std::clamp<int64_t>(held - reserve, 0, after);
            if (lost >= Lost || !held)
                return Drop("late");
        }
        if (held >= 0)
        {
            ++proven;
            if (++good >= Good)
            {
                good = 0;
                pause = FirstRest;
            }
        }
        if (rest)
        {
            --rest;
            return;
        }
        if (mean < (holding ? Shortest - 1000 : Shortest))
        {
            if (holding || early)
                Gap();
            return;
        }
        if (seen < Window)
            return;
        auto sorted = latest;
        std::nth_element(sorted.begin(), sorted.begin() + 1, sorted.end());
        const int64_t spare = sorted[1], wanted = std::max<int64_t>(spare - reserve, 0);
        if (!holding)
            Try(spare >= reserve, reading, reserve + Beyond);
        else if (spare < Tight)
            Drop("tight");
        else
            after = wanted > after ? std::min(wanted, after + Rise) : std::max(wanted, after - Fall);
    }

  private:
    // Not held yet, and by what was seen there is room: is there?
    void Try(bool room, int64_t reading, int64_t enough)
    {
        if (!early)
        {
            auto sorted = readings;
            std::nth_element(sorted.begin(), sorted.begin() + Window / 2, sorted.end());
            usual = sorted[Window / 2];
        }
        shown = room && reading > usual + Longer ? shown + 1 : 0;
        if (!room)
            early = tries = 0;
        else if (shown >= Shown)
            Drop("reading");
        else if (early < enough)
            early = std::min(early + Step, enough);
        else if (++tries >= Tries)
        {
            holding = true;
            after = early = proven = tries = shown = 0;
        }
    }

    const char* dropped = "none";
    void Drop(const char* why)
    {
        dropped = why;
        if (proven < Proof)
            pause = std::max(pause, Doubt);
        rest = pause;
        pause = std::min(2 * pause, LongestRest);
        good = 0;
        Gap();
    }

    std::array<int64_t, Window> latest {}, readings {};
    int64_t after = 0, early = 0, mean = 0, usual = 0;
    int at = 0, seen = 0, lost = 0, good = 0, proven = 0, tries = 0, shown = 0, rest = 0, pause = FirstRest;
    bool holding = false;
};
} // namespace latency219
