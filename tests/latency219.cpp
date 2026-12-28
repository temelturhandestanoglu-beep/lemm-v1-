// 2.1.19: the later start of tools/dx9-x86/Latency219.h on a model of the chain a 32-bit game's frame goes through: the game,
// the bridge, the host, NR and frame generation, all of them on one graphics card. The times are those of the World at War and
// Call of Duty 2 sessions of 24 December 2026, and of games at 4K with 30 frames a second. No game and no graphics card run here.
#include "../tools/dx9-x86/Latency219.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <random>
#include <utility>
#include <vector>

namespace
{
// What the card makes of the game's drawing while NR runs: how fast NR and the drawing go on beside each other; or (every) the
// drawing gets its turn only between slices of NR that long, or (negative) after all of it, NR waiting for what was there first.
// Drawing goes in the order it came in. The sessions rule the last one out: the pacer's own copies were done .4 to .6 ms after
// they were asked for, at any point of NR's 10 ms and more. It is here to show what the start does on a card it was not made for.
struct Card
{
    const char* name;
    double nr, drawing, every;
};
constexpr Card Cards[] { { "beside each other", 1, 1, 0 },   { "half and half", .55, .55, 0 }, { "drawing first", .35, .8, 0 },
                         { "slices of 4 ms", 0, 1, 4 },      { "slices of 8 ms", 0, 1, 8 },    { "after all of NR", 0, 1, -1 } };
struct Load
{
    const char* name;
    double nr, generation, game, drawing, readback, copy, upload; // ms
    double hitches, noise;
    int change = 0;      // 1: heavier and lighter scenes in turn, 2: short waves of a slow game
    double least = 0;    // the latency that must be won where the card draws beside NR, ms
    double later = 1.2;  // how much later than before the slowest of a hundred frames may come, ms
    bool full = false;   // the card has the game's drawing and NR for all of a frame: there is nothing to win
};
constexpr Load Loads[] {
    { "World at War, 3.00", 13.25, 2.4, 2.5, .9, .3, .6, .8, .004, .25, 0, 12 },
    { "Call of Duty 2, 2.00", 11.5, 1.6, 1, .6, .3, .6, .8, .004, .25, 0, 10 },
    { "4K, a light game", 29, 3.3, 2.5, 2, .7, 2, 2, .004, .4, 0, 30 },
    { "4K, a heavy game", 26, 3.3, 12, 8, .7, 2, 2, .004, .4, 0, 14 },
    { "4K, uneven", 28, 3.3, 4, 3, .7, 2, 2, .03, .8, 0, 25 },
    { "4K, changing scenes", 28, 3.3, 4, 3, .7, 2, 2, .004, .4, 1, 25 },
    { "4K, waves", 28, 3.3, 4, 3, .7, 2, 2, .004, .4, 2, 25 },
    { "light NR", 7, 2, 3, .9, .3, .6, .8, .004, .25 },
    { "the game is slowest", 6, 1.5, 14, .9, .3, .6, .8, .004, .25 },
    // (with the start reckoned from the last answer, two beats back, these came in turn 37 and 7 ms after one another)
    { "draws for 3 ms", 13.25, 2.4, 2.5, 3, .3, .6, .8, .004, .25, 0, 13 },
    { "draws for 5 ms", 13.25, 2.4, 2.5, 5, .3, .6, .8, .004, .25, 0, 8 },
    { "draws for 8 ms", 13.25, 2.4, 2.5, 8, .3, .6, .8, .004, .25, 0, 0, 1.2, true },
    { "draws for 11 ms", 13.25, 2.4, 2.5, 11, .3, .6, .8, .004, .25, 0, 0, 1.2, true },
    { "draws and thinks", 13.25, 2.4, 8, 8, .3, .6, .8, .004, .25, 0, 0, 1.2, true },
};
// What a session goes through besides: a frame from which NR takes this long (0: as the load says), the game stands still for
// this long, or the host tells nothing for so many frames.
struct Turn
{
    int at = 0;
    double nr = 0, pause = 0;
    int mute = 0;
};
struct Result
{
    double latency = 0, fps = 0, p99 = 0, longest = 0, uneven = 0, late = 0, held = 0, ripple = 0;
    std::vector<double> gaps;                             // between one real frame shown and the next, from the first on
};
constexpr double Step = .02;

// The start as it was at first, reckoned from the last answer, two beats back. It must not pass: a game that draws for long then
// comes in turn late and early, and a start that fitted before a loading screen holds the frames after it.
struct Told
{
    std::array<int64_t, 64> latest {};
    int64_t after = 0, mean = 0;
    int at = 0, seen = 0, lost = 0, good = 0, rest = 0, pause = 300;
    void Frame(int64_t began, int64_t waited, int64_t behind, int64_t period, bool held)
    {
        mean = mean ? mean + (std::min<int64_t>(period, 200000) - mean) / 32 : period;
        const int64_t reserve = std::clamp<int64_t>(mean / 5, 3000, 7000);
        const bool empty = behind < 300;
        latest[size_t(at)] = began + std::max<int64_t>(waited, 0) + (empty ? -reserve : behind);
        at = (at + 1) % 64;
        seen = std::min(seen + 1, 64);
        if (!empty)
            lost = 0;
        else if (held)
        {
            after = std::max<int64_t>(after - reserve, 0);
            if (++lost >= 3)
            {
                after = at = seen = lost = good = 0;
                rest = std::exchange(pause, std::min(2 * pause, 20000));
                return;
            }
        }
        if (held && ++good >= 2000)
            good = 0, pause = 300;
        if (rest && rest--)
            return;
        if (mean < 12000)
            after = std::max<int64_t>(after - 500, 0);
        if (seen < 64 || mean < 12000)
            return;
        auto sorted = latest;
        std::nth_element(sorted.begin(), sorted.begin() + 1, sorted.end());
        const int64_t wanted = sorted[1] - reserve;
        if (!after)
            after = std::clamp<int64_t>(began, 0, std::max<int64_t>(wanted, 0));
        after = std::max<int64_t>(wanted > after ? std::min(wanted, after + 100) : std::max(wanted, after - 500), 0);
    }
};

// Off: as it was; Beat: the later start; Answered: the answer to every frame waited for at once (Pipelined=false); Two: Told.
enum Mode { Off, Beat, Answered, Two };
Result run(const Load& load, const Card& card, Mode mode, int frames, unsigned seed, const std::vector<Turn>& turns = {})
{
    // What a frame costs is drawn beforehand, by its number: the same frames whatever the start does.
    std::mt19937_64 random(seed);
    const auto gauss = [&](double mean, double spread) { return std::normal_distribution<double>(mean, spread)(random); };
    const auto chance = [&] { return std::uniform_real_distribution<double>(0, 1)(random); };
    struct Cost { double own, draws, nr, generation, overslept, noticed; bool mute; };
    std::vector<Cost> costs(size_t(frames) + 64);
    double drift = 0;
    for (int i = 0; i < int(costs.size()); ++i)
    {
        drift = .995 * drift + gauss(0, .03);
        const double slow = load.change == 1 ? ((i / 900) % 3 == 1 ? 8 : 0) : load.change == 2 && (i / 40) % 6 == 1 ? 9 : 0;
        const double light = load.change == 1 && (i / 900) % 3 == 2 ? 5 : 0;
        const double hitch = chance(), hitchNr = chance(), by = chance(), byNr = chance();
        double nr = load.nr;
        bool mute = false;
        for (const Turn& turn : turns)
        {
            if (turn.nr && i >= turn.at)
                nr = turn.nr;
            mute = mute || (i >= turn.at && i < turn.at + turn.mute);
        }
        costs[size_t(i)] = { std::max(.6, gauss(load.game + slow, .25)) + (hitch < load.hitches ? 2 + 8 * by : 0), std::max(.2, gauss(load.drawing, .12)),
                             std::max(1., nr - light + drift + gauss(0, load.noise)) + (hitchNr < load.hitches ? 2 + 6 * byNr : 0),
                             std::max(.2, gauss(load.generation, .15)), std::max(0., gauss(.15, .15)), .1 + .5 * std::fmod(7 * by, 1), mute };
        for (const Turn& turn : turns)
            costs[size_t(i)].own += turn.at == i ? turn.pause : 0;
    }
    const auto cost = [&](int i) -> const Cost& { return costs[std::min(size_t(i), costs.size() - 1)]; };
    struct Work { double left; double* done; };
    std::deque<Work> drawing;                             // the card's graphics work, in the order it came in
    // What becomes of a frame: when the game began it and handed it over, how long it waited for the answer, was read back after
    // it and lay ready in the host, when the card was free for it, when frame generation was done, the time beyond the beat it
    // was held to (-1: not held).
    struct Seen { double began = 0, handed = 0, waited = 0, reading = 0, behind = 0, freed = -1, generated = -1; int64_t by = -1; };
    std::vector<Seen> seen(size_t(frames) + 64);
    double t = 0;
    // The game.
    enum { Beaten, Held, Making, Waiting, Reading, Copying, Answer } game = Held;
    int k = 0;                                            // the frame it is at
    double until = 0, limit = 0, drawn = 0, read = 0, present = 0, back = 0;
    bool drew = false;
    // The host.
    enum { Idle, Uploading, Queued, Recording } host = Idle;
    int at = -1, given = -1, finished = -1, told = -1, answering = -1;
    double hostUntil = 0, ready = 0, answerAt = -1;
    double nr = 0, nrDone = 0, period = 0, shownLast = 0;
    std::vector<double> shows;
    // The later start, and the first one.
    latency219::Start start;
    Told two;
    struct { double began = 0, waited = 0, period = 0; bool held = false, known = false; } mine;
    double anchor = -1, heldSum = 0;
    bool held = false;
    while (int(shows.size()) < frames)
    {
        for (bool more = true; more;)
        {
            more = false;
            switch (game)
            {
            case Beaten:                                  // for the card to begin with the frame just handed over
                if (const double freed = seen[size_t(k - 1)].freed; freed >= 0 && t >= freed + cost(k).noticed)
                {
                    seen[size_t(k)].by = start.After();
                    until = std::min(freed + start.After() / 1000. + cost(k).overslept, limit);
                }
                else if (t < limit)
                    break;
                else
                    start.Miss();
                game = Held;
                [[fallthrough]];
            case Held:
                if (t < until)
                    break;
                seen[size_t(k)].began = t;
                heldSum += k ? t - back : 0;
                drew = false;
                until = t + cost(k).own;
                game = Making;
                [[fallthrough]];
            case Making:
                if (!drew && t >= until - .4 * cost(k).own)
                {
                    drew = true;
                    drawing.push_back({ cost(k).draws, &drawn });
                }
                if (t < until)
                    break;
                present = t;
                read = -1;
                drawing.push_back({ load.readback, &read });
                game = Waiting;
                [[fallthrough]];
            case Waiting:
                if (told < k - 1)
                    break;
                seen[size_t(k)].waited = t - present;
                game = Reading;
                [[fallthrough]];
            case Reading:
                if (read < 0)
                    break;
                until = t + load.copy;
                game = Copying;
                break;
            case Copying:
            {
                if (t < until)
                    break;
                given = k;
                seen[size_t(k)].handed = t;
                seen[size_t(k)].reading = t - present - seen[size_t(k)].waited;
                const double since = k ? t - seen[size_t(k - 1)].handed : 0;
                if (mode == Beat && k >= 3)
                {
                    // As bridge.h does (LetGo): the frame whose answer is here, and the beat before it.
                    const Seen &frame = seen[size_t(k - 1)], &before = seen[size_t(k - 2)];
                    const double span = frame.handed - before.handed;
                    if (!cost(k - 1).mute && !cost(k - 2).mute && span < 250)
                        start.Frame(int64_t((frame.began + frame.waited + frame.behind - before.freed) * 1000), int64_t(frame.behind * 1000), int64_t(frame.reading * 1000), int64_t(span * 1000), frame.by);
                    if (since >= 250 || cost(k - 1).mute)
                        start.Gap();
                }
                if (mode == Two && mine.known && told >= 0 && !cost(told).mute)
                    two.Frame(int64_t(mine.began * 1000), int64_t(mine.waited * 1000), int64_t(seen[size_t(told)].behind * 1000), int64_t(mine.period * 1000), mine.held);
                mine = { anchor >= 0 ? seen[size_t(k)].began - anchor : 0, seen[size_t(k)].waited, since, held, anchor >= 0 && since < 250 };
                anchor = told >= 0 && !cost(told).mute ? seen[size_t(told)].freed : -1;
                back = until = t;
                limit = t + latency219::Start::Longest / 1000.;
                ++k;
                game = mode == Answered ? Answer : mode == Beat && start.Held() ? Beaten : Held;
                if (mode == Two && two.after && anchor >= 0 && anchor + two.after / 1000. > t)
                    until = std::min(anchor + two.after / 1000., t + 60) + cost(k).overslept;
                if (mode == Beat && !start.Held() && start.Early())
                    until = t + start.Early() / 1000. + cost(k).overslept;
                held = until > t;
                more = true;
                break;
            }
            case Answer:
                if (told < k - 1)
                    break;
                until = back = t;
                game = Held;
                more = true;
                break;
            }
        }
        switch (host)
        {
        case Idle:
            if (given <= at || answerAt >= 0)
                break;
            at = given;
            host = Uploading;
            hostUntil = t + load.upload;
            break;
        case Uploading:
            if (t < hostUntil)
                break;
            ready = t;
            host = Queued;
            [[fallthrough]];
        case Queued:
            if (finished < at - 1)
                break;
            seen[size_t(at)].behind = t - ready;
            seen[size_t(at)].freed = t;
            host = Recording;
            hostUntil = t + 1;
            break;
        case Recording:
            if (t < hostUntil)
                break;
            nr = cost(at).nr;
            nrDone = 0;
            answerAt = t + 3;
            answering = at;
            host = Idle;
            break;
        }
        if (answerAt >= 0 && t >= answerAt)
        {
            told = answering;
            answerAt = -1;
        }
        // The card.
        const bool both = nr > 0 && !drawing.empty();
        double forNr = 1, forDrawing = 1;
        if (both && card.every == 0)
            forNr = card.nr, forDrawing = card.drawing;
        else if (both && nrDone > 0 && (card.every < 0 || std::fmod(nrDone, card.every) >= Step * 1.01))
            forDrawing = 0;
        else if (both)
            forNr = 0;
        const bool draw = !drawing.empty();
        if (nr > 0)
        {
            nr -= Step * forNr;
            nrDone += Step * forNr;
            if (nr <= 0)
            {
                nr = 0;
                ++finished;
                drawing.push_back({ cost(finished).generation, &seen[size_t(finished)].generated });
            }
        }
        if (draw && (drawing.front().left -= Step * forDrawing) <= 0)
        {
            *drawing.front().done = t + Step;
            drawing.pop_front();
        }
        // (one after the other: the next NR may be done before frame generation had its turn after the last)
        while (int(shows.size()) < frames && seen[shows.size()].generated >= 0)
        {
            const double since = shownLast > 0 ? t - shownLast : 16;
            period = period > 0 ? .9 * period + .1 * since : since;
            shownLast = t;
            shows.push_back(t + period / 2);
        }
        t += Step;
    }
    Result r;
    const auto shown = [&](size_t i) { return seen[i].generated; };
    for (size_t i = 1; i < size_t(frames); ++i)
        r.gaps.push_back(shown(i) - shown(i - 1));
    std::vector<double> gaps;
    const size_t from = size_t(frames) / 6;
    double sum = 0, error = 0, ripple = 0;
    for (size_t i = from; i < size_t(frames); ++i)
    {
        r.latency += (shows[i] - seen[i].began) / double(size_t(frames) - from);
        gaps.push_back(shows[i] - shows[i - 1]);
        sum += gaps.back();
        error += std::pow(gaps.back() - (seen[i].began - seen[i - 1].began), 2);
        ripple += std::pow(shown(i) - 2 * shown(i - 1) + shown(i - 2), 2);
    }
    const double mean = sum / double(gaps.size());
    for (const double g : gaps)
        r.late += 1000. * (g > 1.2 * mean) / double(gaps.size());
    r.uneven = std::sqrt(error / double(gaps.size()));    // what is shown against what the game's own clock moved by
    r.ripple = std::sqrt(ripple / double(gaps.size()));   // a frame against the one before it: late and early in turn
    std::sort(gaps.begin(), gaps.end());
    r.fps = 1000 / mean;
    r.p99 = gaps[gaps.size() * 99 / 100];
    r.longest = gaps.back();
    r.held = heldSum / k;
    return r;
}
int failures = 0;
void require(bool ok, const char* what, const Load& load, const Card& card)
{
    if (!ok)
    {
        std::printf("FAIL %s, %s: %s\n", load.name, card.name, what);
        ++failures;
    }
}
void check(bool ok, const char* what)
{
    if (!ok)
    {
        std::printf("FAIL %s\n", what);
        ++failures;
    }
}
} // namespace

int main(int argc, char** argv)
{
    // Two that must not pass. "answer": the simple way, every answer waited for at once (Pipelined=false), which costs frames.
    // "two": the start reckoned from the last answer.
    const char* what = argc > 1 ? argv[1] : "";
    const Mode mode = !std::strcmp(what, "answer") ? Answered : !std::strcmp(what, "two") ? Two : Beat;
    const int frames = argc > 2 ? std::atoi(argv[2]) : 2400;
    // Three sessions of each: chance makes one of them stutter more often than another.
    const unsigned seeds[] { 5, 6, 7 };
    const auto sessions = [&](const Load& load, const Card& card, Mode how)
    {
        Result all;
        for (const unsigned seed : seeds)
        {
            const Result r = run(load, card, how, frames, seed);
            all.latency += r.latency / 3; all.fps += r.fps / 3; all.p99 += r.p99 / 3; all.uneven += r.uneven / 3; all.late += r.late / 3; all.held += r.held / 3; all.ripple += r.ripple / 3;
            all.longest = std::max(all.longest, r.longest);
        }
        return all;
    };
    for (const Load& load : Loads)
        for (const Card& card : Cards)
        {
            const Result was = sessions(load, card, Off), is = sessions(load, card, mode);
            std::printf("%-21s %-17s latency %5.1f -> %5.1f ms, %.2f -> %.2f fps, p99 %.1f -> %.1f, longest %.1f -> %.1f, uneven %.2f -> %.2f, ripple %.2f -> %.2f, late %.1f -> %.1f in 1000, held %.1f\n",
                        load.name, card.name, was.latency, is.latency, was.fps, is.fps, was.p99, is.p99, was.longest, is.longest, was.uneven, is.uneven, was.ripple, is.ripple, was.late, is.late, is.held);
            require(is.latency <= was.latency + .1, "the latency rose", load, card);
            require(is.fps >= (card.every < 0 ? .99 : .998) * was.fps, "the frame rate fell", load, card);
            require(is.ripple <= was.ripple + .3, "frames come in turn late and early", load, card);
            if (card.every < 0)                           // (a card the start was not made for)
                continue;
            require(is.p99 <= was.p99 + load.later && is.longest <= was.longest + 4, "a frame came later than before", load, card);
            require(is.uneven <= was.uneven + load.later / 2 && is.late <= was.late + 4, "the frames come less evenly", load, card);
            if (card.every == 0 && !load.full)
                require(is.latency <= was.latency - load.least, "too little latency was won", load, card);
        }
    // A loading screen, a scene that changes from one frame to the next, a host that tells nothing for a while: what was a good
    // start before must not hold the frames after it. Each against the same session as it was, from the frame after the turn on.
    const struct { const char* name; double nr; std::vector<Turn> turns; } changes[] {
        { "loading, then light", 32.5, { { 1000, 16.5 }, { 1001, 0, 600 } } },
        { "loading, then heavy", 16.5, { { 1000, 32.5 }, { 1001, 0, 600 } } },
        { "suddenly light", 32.5, { { 1000, 16.5 } } },
        { "suddenly lighter", 32.5, { { 1000, 24.5 } } },
        { "suddenly heavy", 16.5, { { 1000, 32.5 } } },
        { "one beat lost, light", 32.5, { { 1000, 16.5 }, { 1000, 0, 0, 1 } } },
        { "a second of silence", 32.5, { { 1030, 16.5 }, { 1000, 0, 0, 60 } } },
        // Synthetic reset, then a second size change. A pause is a gap in game input.
        { "CoD2 reset A-B-A", 16.5, { { 1000, 24.5, 350 }, { 1100, 16.5, 350 } } },
        { "CoD2 same size reset", 16.5, { { 1000, 0, 300 } } },
        { "NR stumbles once", 16.5, { { 1000, 28.5 }, { 1001, 16.5 } } },
    };
    for (const auto& change : changes)
        for (const Card& card : Cards)
        {
            const Load load { change.name, change.nr, 2.4, 2.5, .9, .3, .6, .8, 0, .05 };
            const Result was = run(load, card, Off, 1400, 5, change.turns), is = run(load, card, mode, 1400, 5, change.turns);
            int late = 0;
            double by = 0, most = 0;
            for (size_t i = 1001; i < was.gaps.size(); ++i)   // (gaps[i]: from frame i to the next one)
                if (const double more = is.gaps[i] - was.gaps[i]; more > 1.5)
                    ++late, by += more, most = std::max(most, more);
            std::printf("%-21s %-17s %d frames late after it, %.1f ms together, %.1f at most\n", change.name, card.name, late, by, most);
            if (card.every >= 0)
                require(late <= 4 && by <= 26 && most <= 10, "what fitted before holds the frames after it", load, card);
        }
    // The rules one by one: NR takes `beat`, the game's frame `needs` until the card can have it, and begins by itself this long
    // after the beat before the last. The card is done with drawing it `hidden` before the answer the game waits for.
    using latency219::Start;
    const auto feed = [](Start& s, int count, int64_t needs, int64_t beat = 16500, int64_t hidden = 20000)
    {
        for (int i = 0; i < count; ++i)
        {
            const int64_t began = s.Held() ? s.After() : 5000 - beat, spare = beat - needs - began;
            s.Frame(beat - needs, std::max<int64_t>(spare, 0), 900 + std::max<int64_t>(s.Early() - hidden, 0), beat, s.Held() ? s.After() : -1);
        }
    };
    const int64_t reserve = 16500 / 5, enough = reserve + Start::Beyond;
    const int trial = int((enough + Start::Step - 1) / Start::Step) + Start::Tries;
    Start s;
    feed(s, Start::Window - 1, 4500);
    check(!s.Held() && !s.Early(), "tried or held before a whole window was measured");
    feed(s, 1, 4500);
    check(!s.Held() && s.Early() == Start::Step, "the room was not tried gently");
    feed(s, trial - 2, 4500);
    check(!s.Held() && s.Early() == enough, "held before the room was tried in full");
    feed(s, 1, 4500);
    check(s.Held() && !s.After() && !s.Early(), "the hold did not begin at the beat itself");
    feed(s, 1, 4500);
    check(s.After() == Start::Rise, "the start did not move on gently");
    feed(s, 1000, 4500);
    check(s.After() == 16500 - 4500 - reserve, "the start did not settle a reserve before the card is free");
    const int64_t settled = s.After();
    s.Frame(settled, 0, 900, 16500, settled);
    check(s.Held() && s.After() <= settled - reserve + Start::Rise, "a card that ran out of work did not move the start back at once");
    s.Frame(settled, 0, 900, 16500, settled);
    check(s.Held() && s.After() <= Start::Rise, "the second in a row did not take the start back to the beat");
    s.Frame(0, 0, 900, 16500, s.After());
    check(!s.Held(), "three in a row did not end the hold");
    feed(s, Start::FirstRest, 4500);
    check(!s.Held() && !s.Early(), "no rest after the hold was ended");
    feed(s, Start::Window + trial, 4500);
    check(s.Held(), "the hold did not come back after its rest");
    // A first held frame that comes too late: the room was not there. Not again for a minute.
    s.Frame(0, 0, 900, 16500, 0);
    check(!s.Held(), "a hold without room went on");
    feed(s, Start::Doubt, 4500);
    check(!s.Held() && !s.Early(), "a hold that was a mistake came back too soon");
    feed(s, Start::Window + trial, 4500);
    check(s.Held(), "a hold that was a mistake never came back");
    // A pause of the game or a lost beat: nothing is held until a whole window is measured again; the rest is not forgotten.
    s.Gap();
    check(!s.Held() && !s.After(), "a pause left the start as it was");
    feed(s, Start::Window - 1, 4500);
    check(!s.Held() && !s.Early(), "tried again before a whole window was measured");
    feed(s, 1 + trial, 4500);
    check(s.Held(), "the hold did not come back after a pause");
    s.Miss();
    s.Gap();
    feed(s, 1000, 4500);
    check(!s.Held() && !s.Early(), "a pause ended the rest");
    // A game the card still draws when it seems to wait: the trial shows it, long before anything comes late.
    s.Reset();
    for (int i = 0; i < 2000; ++i)
    {
        feed(s, 1, 4500, 16500, 1000);
        check(!s.Held() && s.Early() <= 1000 + Start::Longer + (Start::Shown + 1) * Start::Step, "held a game the card has no room for");
    }
    // (one that takes its time to be read back every now and then is not taken for one)
    s.Reset();
    for (int i = 0; i < Start::Window + trial; ++i)
        s.Frame(12000, 9000, i % 4 ? 900 : 4000, 16500, -1);
    check(s.Held(), "a reading that is slow now and then ended the trial");
    // Where nothing is to be held: a game that draws or thinks for as long as NR runs, one that is slower, one that is fast already.
    s.Reset();
    feed(s, 1000, 16500 - reserve + 100);
    check(!s.Held() && !s.Early(), "held a game that has no time to spare");
    s.Reset();
    for (int i = 0; i < 1000; ++i)
        s.Frame(9000, 0, 900, 16500, -1);
    check(!s.Held() && !s.Early(), "held a game no frame of which ever lay ready");
    s.Reset();
    feed(s, 1000, 3000, 10000);
    check(!s.Held() && !s.Early(), "held a game that is fast already");
    // (and one that grows a little faster than that is not let go and held in turn)
    s.Reset();
    feed(s, 1000, 3000, 12200);
    check(s.Held(), "let go of a game at 82 frames a second");
    feed(s, 1000, 3000, 11800);
    check(s.Held(), "let go of a game at 85 frames a second that was held at 82");
    s.Reset();
    feed(s, 1000, 4500);
    for (int i = 0; i < 40; ++i)                          // (the card is suddenly free earlier: a little at a time, never at once)
    {
        const int64_t before = s.After();
        s.Frame(before + 1500, 1500, 900, 16500, before);
        check(s.After() >= before - Start::Fall && s.After() <= before, "the start jumped");
    }
    if (failures)
        return 1;
    std::puts("PASS latency219");
    return 0;
}
