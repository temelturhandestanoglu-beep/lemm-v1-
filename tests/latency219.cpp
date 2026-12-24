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
};
constexpr Load Loads[] {
    { "World at War, 3.00", 13.25, 2.4, 2.5, .9, .3, .6, .8, .004, .25, 0, 12 },
    { "Call of Duty 2, 2.00", 11.5, 1.6, 1, .6, .3, .6, .8, .004, .25, 0, 10 },
    { "4K, a light game", 29, 3.3, 2.5, 2, .7, 2, 2, .004, .4, 0, 30 },
    { "4K, a heavy game", 26, 3.3, 12, 8, .7, 2, 2, .004, .4, 0, 14 },
    { "4K, uneven", 28, 3.3, 4, 3, .7, 2, 2, .03, .8, 0, 25 },
    { "4K, changing scenes", 28, 3.3, 4, 3, .7, 2, 2, .004, .4, 1, 25 },
    { "4K, waves", 28, 3.3, 4, 3, .7, 2, 2, .004, .4, 2, 25, 2.8 },
    { "light NR", 7, 2, 3, .9, .3, .6, .8, .004, .25 },
    { "the game is slowest", 6, 1.5, 14, .9, .3, .6, .8, .004, .25 },
};
struct Result
{
    double latency = 0, fps = 0, p99 = 0, longest = 0, uneven = 0, late = 0, held = 0;
};
constexpr double Step = .02;

// mode 0: as it was, 1: the later start, 2: the answer to every frame waited for at once (Pipelined=false)
Result run(const Load& load, const Card& card, int mode, int frames, unsigned seed)
{
    // What a frame costs is drawn beforehand, by its number: the same frames whatever the start does.
    std::mt19937_64 random(seed);
    const auto gauss = [&](double mean, double spread) { return std::normal_distribution<double>(mean, spread)(random); };
    const auto chance = [&] { return std::uniform_real_distribution<double>(0, 1)(random); };
    struct Cost { double own, draws, nr, generation, overslept; };
    std::vector<Cost> costs(size_t(frames) + 8);
    double drift = 0;
    for (int i = 0; i < int(costs.size()); ++i)
    {
        drift = .995 * drift + gauss(0, .03);
        const double slow = load.change == 1 ? ((i / 900) % 3 == 1 ? 8 : 0) : load.change == 2 && (i / 40) % 6 == 1 ? 9 : 0;
        const double light = load.change == 1 && (i / 900) % 3 == 2 ? 5 : 0;
        const double hitch = chance(), hitchNr = chance(), by = chance(), byNr = chance();
        costs[size_t(i)] = { std::max(.6, gauss(load.game + slow, .25)) + (hitch < load.hitches ? 2 + 8 * by : 0), std::max(.2, gauss(load.drawing, .12)),
                             std::max(1., load.nr - light + drift + gauss(0, load.noise)) + (hitchNr < load.hitches ? 2 + 6 * byNr : 0),
                             std::max(.2, gauss(load.generation, .15)), std::max(0., gauss(.15, .15)) };
    }
    struct Work { double left; double* done; };
    std::deque<Work> drawing;                             // the card's graphics work, in the order it came in
    double t = 0;
    // The game.
    enum { Held, Making, Waiting, Reading, Copying, Answer } game = Held;
    int k = 0;                                            // the frame it is at
    double until = 0, own = 0, draws = 0, drawn = 0, read = 0, present = 0, answered = 0, handed = 0, back = 0;
    bool drew = false, held = false;
    const auto next = [&]
    {
        const Cost& cost = costs[std::min(size_t(k), costs.size() - 1)];
        own = cost.own;
        draws = cost.draws;
    };
    next();
    // The host, and what its answer tells.
    enum { Idle, Uploading, Queued, Recording } host = Idle;
    int at = -1, given = -1, finished = -1, told = -1, answering = -1;
    double hostUntil = 0, ready = 0, behind = 0, freed = 0, answerAt = -1, toldBehind = 0, toldFreed = -1;
    double nr = 0, nrDone = 0, generated = -1, period = 0, shownLast = 0;
    bool generating = false;
    std::vector<double> begins, shows;
    // The later start.
    latency219::Start start;
    struct Mine { double began = 0, waited = 0, period = 0; bool held = false, known = false; } mine;
    double anchor = -1, began = 0, heldSum = 0;
    while (int(shows.size()) < frames)
    {
        for (bool more = true; more;)
        {
            more = false;
            switch (game)
            {
            case Held:
                if (t < until)
                    break;
                begins.push_back(t);
                began = anchor >= 0 ? t - anchor : 0;
                heldSum += k ? t - back : 0;
                drew = false;
                until = t + own;
                game = Making;
                [[fallthrough]];
            case Making:
                if (!drew && t >= until - .4 * own)
                {
                    drew = true;
                    drawing.push_back({ draws, &drawn });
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
                answered = t;
                game = Reading;
                [[fallthrough]];
            case Reading:
                if (read < 0)
                    break;
                until = t + load.copy;
                game = Copying;
                break;
            case Copying:
                if (t < until)
                    break;
                given = k;
                if (mine.known)
                    start.Frame(int64_t(mine.began * 1000), int64_t(mine.waited * 1000), int64_t(toldBehind * 1000), int64_t(mine.period * 1000), mine.held);
                mine = { began, answered - present, t - handed, held, anchor >= 0 };
                handed = back = t;
                ++k;
                next();
                anchor = told >= 0 ? toldFreed : -1;
                game = mode == 2 ? Answer : Held;
                until = t;
                if (mode == 1 && start.After() && anchor >= 0 && anchor + start.After() / 1000. > t)
                    until = std::min(anchor + start.After() / 1000., t + latency219::Start::Longest / 1000.) + costs[std::min(size_t(k), costs.size() - 1)].overslept;
                held = until > t;
                more = true;
                break;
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
            behind = t - ready;
            freed = t;
            host = Recording;
            hostUntil = t + 1;
            break;
        case Recording:
            if (t < hostUntil)
                break;
            nr = costs[std::min(size_t(at), costs.size() - 1)].nr;
            nrDone = 0;
            answerAt = t + 3;
            answering = at;
            host = Idle;
            break;
        }
        if (answerAt >= 0 && t >= answerAt)
        {
            told = answering;
            toldBehind = behind;
            toldFreed = freed;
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
                generated = -1;
                generating = true;
                drawing.push_back({ costs[std::min(size_t(finished), costs.size() - 1)].generation, &generated });
            }
        }
        if (draw && (drawing.front().left -= Step * forDrawing) <= 0)
        {
            *drawing.front().done = t + Step;
            drawing.pop_front();
        }
        if (generating && generated >= 0)
        {
            generating = false;
            const double since = shownLast > 0 ? t - shownLast : 16;
            period = period > 0 ? .9 * period + .1 * since : since;
            shownLast = t;
            shows.push_back(t + period / 2);
        }
        t += Step;
    }
    Result r;
    std::vector<double> gaps;
    const size_t from = size_t(frames) / 6;
    double sum = 0, error = 0;
    for (size_t i = from; i < size_t(frames); ++i)
    {
        r.latency += (shows[i] - begins[i]) / double(size_t(frames) - from);
        gaps.push_back(shows[i] - shows[i - 1]);
        sum += gaps.back();
        error += std::pow(gaps.back() - (begins[i] - begins[i - 1]), 2);
    }
    const double mean = sum / double(gaps.size());
    for (const double g : gaps)
        r.late += 1000. * (g > 1.2 * mean) / double(gaps.size());
    std::sort(gaps.begin(), gaps.end());
    r.fps = 1000 / mean;
    r.p99 = gaps[gaps.size() * 99 / 100];
    r.longest = gaps.back();
    r.uneven = std::sqrt(error / double(gaps.size()));    // what is shown against what the game's own clock moved by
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
    // "answer": the simple way, every answer waited for at once (Pipelined=false). It must not pass: it costs frames.
    const int mode = argc > 1 && !std::strcmp(argv[1], "answer") ? 2 : 1;
    const int frames = argc > 2 ? std::atoi(argv[2]) : 2400;
    // Three sessions of each: chance makes one of them stutter more often than another.
    const unsigned seeds[] { 5, 6, 7 };
    const auto sessions = [&](const Load& load, const Card& card, int how)
    {
        Result all;
        for (const unsigned seed : seeds)
        {
            const Result r = run(load, card, how, frames, seed);
            all.latency += r.latency / 3; all.fps += r.fps / 3; all.p99 += r.p99 / 3; all.uneven += r.uneven / 3; all.late += r.late / 3; all.held += r.held / 3;
            all.longest = std::max(all.longest, r.longest);
        }
        return all;
    };
    for (const Load& load : Loads)
        for (const Card& card : Cards)
        {
            const Result was = sessions(load, card, 0), is = sessions(load, card, mode);
            std::printf("%-21s %-17s latency %5.1f -> %5.1f ms, %.2f -> %.2f fps, p99 %.1f -> %.1f, longest %.1f -> %.1f, uneven %.2f -> %.2f, late %.1f -> %.1f in 1000, held %.1f\n",
                        load.name, card.name, was.latency, is.latency, was.fps, is.fps, was.p99, is.p99, was.longest, is.longest, was.uneven, is.uneven, was.late, is.late, is.held);
            if (card.every < 0)
            {
                require(is.fps >= .975 * was.fps && is.latency <= was.latency + .1, "a card the start was not made for lost too much", load, card);
                continue;
            }
            require(is.fps >= .998 * was.fps, "the frame rate fell", load, card);
            // (once or twice in a session the start passes the moment frame generation needs the card: the game's drawing is in its way then)
            require(is.p99 <= was.p99 + load.later && is.longest <= was.longest + 4 + load.drawing / .55, "a frame came later than before", load, card);
            require(is.uneven <= was.uneven + load.later / 2 && is.late <= was.late + 4, "the frames come less evenly", load, card);
            require(is.latency <= was.latency + .1, "the latency rose", load, card);
            if (card.every == 0)
                require(is.latency <= was.latency - load.least, "too little latency was won", load, card);
        }
    // The rules one by one: a card that is free `beat` after the last time, a frame that lies ready `spare` before it.
    using latency219::Start;
    const auto feed = [](Start& s, int count, int64_t spare, int64_t from = 4000)
    {
        for (int i = 0; i < count; ++i)
        {
            const int64_t began = std::max(from, s.After()), left = spare - (began - from);
            s.Frame(began, 0, std::max<int64_t>(left, 0), 16500, s.After() > from);
        }
    };
    Start s;
    feed(s, Start::Window - 1, 12000);
    check(!s.After(), "held before a whole window was measured");
    feed(s, 1, 12000);
    check(s.After() == 4000 + Start::Rise, "the hold did not begin gently, from where the game stood");
    feed(s, 1000, 12000);
    check(s.After() == 4000 + 12000 - 16500 / 5, "the start did not settle a reserve before the card is free");
    s.Frame(s.After(), 0, 0, 16500, true);
    check(s.After() <= 4000 + 12000 - 2 * (16500 / 5) + Start::Rise, "a card that ran out of work did not move the start back at once");
    s.Frame(s.After(), 0, 0, 16500, true);
    s.Frame(s.After(), 0, 0, 16500, true);
    check(!s.After(), "three in a row did not end the hold");
    feed(s, Start::FirstRest, 12000);
    check(!s.After(), "no rest after the hold was ended");
    feed(s, Start::Window, 12000);
    check(s.After() > 4000, "the hold did not come back after its rest");
    s.Reset();
    feed(s, 1000, 0);
    check(!s.After(), "held a game that has no time to spare");
    s.Reset();
    feed(s, 1000, 2500);
    check(s.After() <= 4000, "held into the reserve");
    s.Reset();
    for (int i = 0; i < 1000; ++i)
        s.Frame(4000, 0, 9000, 10000, false);
    check(!s.After(), "held a game that is fast already");
    s.Reset();
    feed(s, 1000, 12000);
    for (int i = 0; i < 40; ++i)                          // (the card is suddenly free earlier: a little at a time, never at once)
    {
        const int64_t before = s.After();
        s.Frame(before, 0, 1500, 16500, true);
        check(s.After() >= before - Start::Fall && s.After() <= before, "the start jumped");
    }
    if (failures)
        return 1;
    std::puts("PASS latency219");
    return 0;
}
