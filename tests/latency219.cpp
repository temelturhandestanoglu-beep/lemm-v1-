// 2.1.19: the hold of tools/dx9-x86/Latency219.h on a model of the chain a 32-bit game's frame goes through: the game, the
// bridge, the host, NR and frame generation, with the card shared between the game's drawing and NR. The times are those of
// the World at War and Call of Duty 2 sessions of 24 December 2026. No game and no graphics card are involved.
#include "../tools/dx9-x86/Latency219.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

namespace
{
// How the card treats the game's drawing while NR runs: beside it, only after all of it, or between its quarters.
enum class Card { Together, After, Between };
constexpr const char* Cards[] = { "together", "after", "between" };
struct Load
{
    const char* name;
    double nr, generation, game, drawing, hitches, noise;
    int change = 0;                  // 1: heavier and lighter scenes in turn, 2: short waves of a slow game
    double least[3] { 0, 0, 0 };     // the latency that must be won, in ms, by card
};
constexpr Load Loads[] {
    { "World at War 3.00", 13.25, 2.4, 2.5, .9, .004, .25, 0, { 8, 0, 6 } },
    { "Call of Duty 2 2.00", 11.5, 1.6, 1., .6, .004, .25, 0, { 7, 0, 6 } },
    { "light NR", 7, 2, 3, .9, .004, .25 },
    { "the game is slowest", 6, 1.5, 14, .9, .004, .25 },
    { "on the edge", 9, 2, 8, .9, .004, .25 },
    { "uneven game", 13.25, 2.4, 4, .9, .03, .8 },
    { "heavy drawing", 13.25, 2.4, 4, 4, .004, .25 },
    { "changing scenes", 13.25, 2.4, 2.5, .9, .004, .25, 1 },
    { "waves", 13.25, 2.4, 2.5, .9, .004, .25, 2 },
};
struct Result
{
    double latency = 0, fps = 0, p99 = 0, p999 = 0, worst = 0, held = 0;
};
constexpr int Frames = 12000, Multiplier = 3;

Result run(const Load& load, Card card, int mode)   // 0 as it was, 1 the hold, 2 the answer collected at every Present
{
    std::mt19937_64 random(5);
    const auto gauss = [&](double mean, double spread) { return std::normal_distribution<double>(mean, spread)(random); };
    const auto chance = [&] { return std::uniform_real_distribution<double>(0, 1)(random); };
    latency219::Hold hold;
    struct Busy { double from, quarters[4]; } nr[3] {};
    double back = 0, answer = 0, finished = 0, card_ = 0, drift = 0, last = 0;
    std::vector<double> begins, shows;
    double heldSum = 0;
    for (int k = 0; k < Frames; ++k)
    {
        drift = .995 * drift + gauss(0, .03);
        const double slow = load.change == 1 ? ((k / 900) % 3 == 1 ? 8 : 0) : load.change == 2 && (k / 40) % 6 == 1 ? 9 : 0;
        const double light = load.change == 1 && (k / 900) % 3 == 2 ? 5 : 0;
        double game = std::max(.6, gauss(load.game + slow, .25)), nrTime = std::max(1., load.nr - light + drift + gauss(0, load.noise));
        const double generation = std::max(.2, gauss(load.generation, .15)), drawing = std::max(.2, gauss(load.drawing, .12));
        if (chance() < load.hitches)
            game += 2 + 8 * chance();
        if (chance() < load.hitches)
            nrTime += 2 + 6 * chance();
        const double oversleep = std::max(0., gauss(.15, .15));
        // When the card is done with something the game gives it at `t`.
        const auto done = [&](double t, double time)
        {
            if (card != Card::Together)
                for (const Busy& b : nr)
                    if (t >= b.from && t < b.quarters[3])
                        for (int i = card == Card::After ? 3 : 0; i < 4; ++i)
                            if (t < b.quarters[i])
                                return b.quarters[i] + time;
            return t + time;
        };
        const double length = mode == 1 ? double(hold.Length()) / 1000 : 0;
        const double begin = back + (length > 0 ? length + oversleep : 0);
        const double present = begin + game, copied = std::max(done(begin + .6 * game, drawing), done(present, .3));
        const double answered = std::max(present, answer), handed = std::max(answered, copied) + .62;
        if (mode == 1)
            hold.Frame(int64_t((answered - present) * 1000), int64_t((handed - answered) * 1000), int64_t((begin - back) * 1000));
        const double woken = std::max(handed + .8, finished);
        const double start = std::max(woken + 1, card_), shared = card == Card::Together ? .4 * (drawing + .3) : drawing + .3;
        Busy b { start, {} };
        for (int i = 0; i < 4; ++i)
            b.quarters[i] = start + nrTime * (i + 1) / 4 + (i == 3 ? shared : 0);
        std::memmove(nr, nr + 1, 2 * sizeof(Busy));
        nr[2] = b;
        const double was = finished;
        finished = b.quarters[3];
        card_ = finished + generation;
        answer = woken + 4;
        back = mode == 2 ? answer : handed + .03;
        begins.push_back(begin);
        shows.push_back(card_ + (Multiplier - 1.) / Multiplier * (k ? finished - was : 16));
        heldSum += begin - last;
        last = handed + .03;
    }
    Result r;
    std::vector<double> gaps;
    const int from = Frames / 10;
    for (int k = from; k < Frames; ++k)
    {
        r.latency += (shows[size_t(k)] - begins[size_t(k)]) / (Frames - from);
        gaps.push_back(shows[size_t(k)] - shows[size_t(k) - 1]);
    }
    double sum = 0;
    for (const double g : gaps)
        sum += g;
    std::sort(gaps.begin(), gaps.end());
    r.fps = 1000 * double(gaps.size()) / sum;
    r.p99 = gaps[gaps.size() * 99 / 100];
    r.p999 = gaps[gaps.size() * 999 / 1000];
    r.worst = gaps.back();
    r.held = heldSum / Frames;
    return r;
}
int failures = 0;
void require(bool ok, const char* what, const Load& load, Card card)
{
    if (!ok)
    {
        std::printf("FAIL %s, card %s: %s\n", load.name, Cards[int(card)], what);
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
    // "answer": the simple way, the answer collected at every Present (Pipelined=false). It must not pass: it costs frames.
    const int mode = argc > 1 && !std::strcmp(argv[1], "answer") ? 2 : 1;
    for (const Load& load : Loads)
        for (const Card card : { Card::Together, Card::After, Card::Between })
        {
            const Result was = run(load, card, 0), is = run(load, card, mode);
            std::printf("%-20s %-8s latency %.1f -> %.1f ms, %.2f -> %.2f fps, p99 %.2f -> %.2f, p99.9 %.2f -> %.2f, longest %.1f -> %.1f\n",
                        load.name, Cards[int(card)], was.latency, is.latency, was.fps, is.fps, was.p99, is.p99, was.p999, is.p999,
                        was.worst, is.worst);
            require(is.fps >= .996 * was.fps, "the frame rate fell", load, card);
            require(is.p99 <= was.p99 + .15 && is.p999 <= was.p999 + .3 && is.worst <= was.worst + 1, "a frame came later than before", load, card);
            require(is.latency <= was.latency + .1, "the latency rose", load, card);
            require(is.latency <= was.latency - load.least[int(card)], "too little latency was won", load, card);
        }
    // The rules one by one.
    using latency219::Hold;
    const auto feed = [](Hold& h, int frames, int64_t idle, int64_t handing = 700)
    {
        for (int i = 0; i < frames; ++i)
        {
            const int64_t held = h.Length();
            h.Frame(idle - held, handing, held);
        }
    };
    Hold h;
    feed(h, Hold::Window - 1, 13000);
    check(h.Length() == 0, "held before a whole window was measured");
    feed(h, 1, 13000);
    check(h.Length() == Hold::Rise, "the hold did not begin gently");
    feed(h, 1000, 13000);
    check(h.Length() == 13000 - Hold::Spare, "the hold did not settle at the idle time less the spare");
    h.Frame(0, 700, h.Length());
    check(h.Length() <= 11000 * 3 / 4 + Hold::Rise, "a late frame did not cut the hold");
    feed(h, 100, 0);
    check(h.Length() == 0, "still held without idle time");
    feed(h, 500, 7500);
    check(h.Length() == 0, "held with too little idle time to begin");
    h.Reset();
    feed(h, 1000, 13000);
    for (int i = 0; i < 200; ++i)
        h.Frame(13000 - h.Length(), h.Length() > 4000 ? 9000 : 700, h.Length());
    check(h.Length() > 0 && h.Length() <= 4000, "the hold stayed at a length the card does not allow");
    int64_t most = 0;
    for (int i = 0; i < 20000; ++i)
    {
        h.Frame(13000 - h.Length(), h.Length() > 4000 ? 9000 : 700, h.Length());
        most = std::max(most, h.Length());
    }
    check(most <= 4000 + 600, "a length the card does not allow is tried by more than a step");
    h.Reset();
    feed(h, 3000, 90000);
    check(h.Length() == Hold::Longest, "no longest hold");
    if (failures)
        return 1;
    std::puts("PASS latency219");
    return 0;
}
