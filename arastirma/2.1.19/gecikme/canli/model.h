// Zincirin modeli (tests/latency219.cpp ile ayni sureler), kare uretimi isi kaybolmaz; kip 0 kapali, 1 bugunku, 3 canli vurus
#include "Eski.h"
#include "/home/claude/sade/kaynak/tools/dx9-x86/Latency219.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <random>
#include <string>
#include <vector>
struct Card { const char* name; double nr, drawing, every; };
constexpr Card Cards[] { { "yan yana", 1, 1, 0 }, { "yari yariya", .55, .55, 0 }, { "once cizim", .35, .8, 0 }, { "4 ms dilim", 0, 1, 4 }, { "8 ms dilim", 0, 1, 8 }, { "NR bitince", 0, 1, -1 } };
struct Load { const char* name; double nr, generation, game, drawing, readback, copy, upload, hitches, noise; int change = 0; double least = 0, later = 1.2; };
constexpr Load Loads[] {
    { "World at War, 3.00", 13.25, 2.4, 2.5, .9, .3, .6, .8, .004, .25, 0, 12 },
    { "Call of Duty 2, 2.00", 11.5, 1.6, 1, .6, .3, .6, .8, .004, .25, 0, 10 },
    { "4K hafif", 29, 3.3, 2.5, 2, .7, 2, 2, .004, .4, 0, 30 },
    { "4K agir", 26, 3.3, 12, 8, .7, 2, 2, .004, .4, 0, 14 },
    { "4K dengesiz", 28, 3.3, 4, 3, .7, 2, 2, .03, .8, 0, 25 },
    { "4K degisen sahne", 28, 3.3, 4, 3, .7, 2, 2, .004, .4, 1, 25 },
    { "4K dalgali", 28, 3.3, 4, 3, .7, 2, 2, .004, .4, 2, 25, 2.8 },
    { "hafif NR", 7, 2, 3, .9, .3, .6, .8, .004, .25 },
    { "en yavas oyun", 6, 1.5, 14, .9, .3, .6, .8, .004, .25 },
    { "1440p, cizim 3", 13.25, 2.4, 2.5, 3, .3, .6, .8, .004, .25 },
    { "1440p, cizim 5", 13.25, 2.4, 2.5, 5, .3, .6, .8, .004, .25 },
    { "1440p, cizim 8", 13.25, 2.4, 2.5, 8, .3, .6, .8, .004, .25 },
    { "1440p, cizim 11", 13.25, 2.4, 2.5, 11, .3, .6, .8, .004, .25 },
    { "1440p, 8 + cizim 8", 13.25, 2.4, 8, 8, .3, .6, .8, .004, .25 },
};
struct Iz { double begin = 0, shown = 0, freed = 0, behind = 0, waited = 0, handed = 0, after = -1; };
struct Result { double latency = 0, fps = 0, p99 = 0, longest = 0, uneven = 0, late = 0, held = 0, ripple = 0; int engaged = 0, dropped = 0; std::vector<Iz> iz; };
constexpr double Step = .02;
struct Script { double (*nr)(int frame, double nr) = nullptr; double (*pause)(int frame) = nullptr; bool (*mute)(int frame) = nullptr; };
inline Result run(const Load& load, const Card& card, int mode, int frames, unsigned seed, Script script = {})
{
    std::mt19937_64 random(seed);
    const auto gauss = [&](double mean, double spread) { return std::normal_distribution<double>(mean, spread)(random); };
    const auto chance = [&] { return std::uniform_real_distribution<double>(0, 1)(random); };
    struct Cost { double own, draws, nr, generation, overslept, lag; };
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
                             std::max(.2, gauss(load.generation, .15)), std::max(0., gauss(.15, .15)), 0 };
        costs[size_t(i)].lag = .1 + std::fmod(by * 7.3, 1.) * .5;
        if (script.nr) costs[size_t(i)].nr = script.nr(i, costs[size_t(i)].nr);
        if (script.pause) costs[size_t(i)].own += script.pause(i);
    }
    const auto cost = [&](int i) -> const Cost& { return costs[std::min(size_t(i), costs.size() - 1)]; };
    struct Work { double left; double* done; };
    std::deque<Work> drawing;
    double t = 0;
    enum { Held, Making, Waiting, Reading, Copying } game = Held;
    int k = 0;
    double until = 0, own = cost(0).own, draws = cost(0).draws, drawn = 0, read = 0, present = 0, answered = 0, handed = 0, back = 0, limit = 0;
    bool drew = false, held = false, beatWait = false;
    enum { Idle, Uploading, Queued, Recording } host = Idle;
    int at = -1, given = -1, finished = -1, told = -1, answering = -1;
    double hostUntil = 0, ready = 0, answerAt = -1, anchorToldFreed = -1;
    std::vector<double> genDone(size_t(frames) + 64, -1);
    double nr = 0, nrDone = 0, period = 0, shownLast = 0;
    std::vector<Iz> iz(size_t(frames) + 64);
    std::vector<double> shows;
    eski219::Start start; latency219::Start live; int engaged = 0, dropped = 0; bool was = false;
    struct Mine { double began = 0, waited = 0, period = 0; bool held = false, known = false; } mine;
    double anchor = -1, began = 0, heldSum = 0;
    std::vector<char> heldFrame(size_t(frames) + 64, 0); std::vector<int64_t> usedAfter(size_t(frames) + 64, 0);
    while (int(shows.size()) < frames)
    {
        for (bool more = true; more;)
        {
            more = false;
            switch (game)
            {
            case Held:
                if (beatWait)
                {   // canli vurus: eldeki kare (k-1) icin kart bosaldi mi
                    if (iz[size_t(k - 1)].freed > 0 && t >= iz[size_t(k - 1)].freed + cost(k).lag)
                    {
                        beatWait = false;
                        until = std::max(t, std::min(iz[size_t(k - 1)].freed + live.After() / 1000. + cost(k).overslept, limit));
                    }
                    else if (t >= limit) beatWait = false, until = t;
                    else break;
                }
                if (t < until) break;
                iz[size_t(k)].begin = t; iz[size_t(k)].after = held ? (mode == 3 ? live.After() : start.After()) / 1000. : -1;
                began = anchor >= 0 ? t - anchor : 0;
                heldSum += k ? t - back : 0;
                heldFrame[size_t(k)] = held; usedAfter[size_t(k)] = live.After();
                drew = false; until = t + own; game = Making;
                [[fallthrough]];
            case Making:
                if (!drew && t >= until - .4 * cost(k).own + 0) { drew = true; drawing.push_back({ draws, &drawn }); }
                if (t < until) break;
                present = t; read = -1; drawing.push_back({ load.readback, &read }); game = Waiting;
                [[fallthrough]];
            case Waiting:
                if (told < k - 1) break;
                answered = t; game = Reading;
                [[fallthrough]];
            case Reading:
                if (read < 0) break;
                until = t + load.copy; game = Copying;
                break;
            case Copying:
                if (t < until) break;
                given = k;
                iz[size_t(k)].waited = answered - present; iz[size_t(k)].handed = t;
                const bool mute = script.mute && script.mute(k);
                if (mode == 1)
                {
                    if (mine.known && !mute) start.Frame(int64_t(mine.began * 1000), int64_t(mine.waited * 1000), int64_t(iz[size_t(told)].behind * 1000), int64_t(mine.period * 1000), mine.held);
                }
                else if (mode == 3)
                {   // karenin cevabi geldi: k-1; onun ve oncekinin vurusu bilinir
                    const int j = k - 1;
                    const double gap = j >= 1 ? iz[size_t(j)].handed - iz[size_t(j - 1)].handed : 0;
                    if (j >= 2 && (gap > 250 || mute)) live.Gap();
                    else if (j >= 2)
                    {
                        const Iz& f = iz[size_t(j)];
                        live.Frame(int64_t((f.begin + f.waited + f.behind - iz[size_t(j - 1)].freed) * 1000), int64_t(f.behind * 1000), int64_t(gap * 1000), heldFrame[size_t(j)] ? int64_t(usedAfter[size_t(j)]) : -1);
                    }
                    if (t - (j >= 0 ? iz[size_t(j)].handed : t) > 250) live.Gap();
                }
                mine = { began, answered - present, t - handed, held, anchor >= 0 && t - handed < 250 };
                handed = back = t;
                ++k; own = cost(k).own; draws = cost(k).draws;
                anchor = told >= 0 && !mute ? iz[size_t(told)].freed : -1;
                game = Held; until = t; held = false; limit = t + (mode == 3 ? 100 : 60);
                if (mode == 1 && start.After() && anchor >= 0 && anchor + start.After() / 1000. > t)
                    until = std::min(anchor + start.After() / 1000., limit) + cost(k).overslept, held = until > t;
                if (live.Held() != was) { was = !was; ++(was ? engaged : dropped); }
                if (mode == 3 && live.Held() && !mute) held = beatWait = true;
                more = true;
                break;
            }
        }
        switch (host)
        {
        case Idle:
            if (given <= at || answerAt >= 0) break;
            ++at; host = Uploading; hostUntil = t + load.upload;
            break;
        case Uploading:
            if (t < hostUntil) break;
            ready = t; host = Queued;
            [[fallthrough]];
        case Queued:
            if (finished < at - 1) break;
            iz[size_t(at)].behind = t - ready; iz[size_t(at)].freed = t;
            host = Recording; hostUntil = t + 1;
            break;
        case Recording:
            if (t < hostUntil) break;
            nr = cost(at).nr; nrDone = 0; answerAt = t + 3; answering = at; host = Idle;
            break;
        }
        if (answerAt >= 0 && t >= answerAt) { told = answering; answerAt = -1; }
        const bool both = nr > 0 && !drawing.empty();
        double forNr = 1, forDrawing = 1;
        if (both && card.every == 0) forNr = card.nr, forDrawing = card.drawing;
        else if (both && nrDone > 0 && (card.every < 0 || std::fmod(nrDone, card.every) >= Step * 1.01)) forDrawing = 0;
        else if (both) forNr = 0;
        const bool draw = !drawing.empty();
        if (nr > 0)
        {
            nr -= Step * forNr; nrDone += Step * forNr;
            if (nr <= 0) { nr = 0; ++finished; drawing.push_back({ cost(finished).generation, &genDone[size_t(finished)] }); }
        }
        if (draw && (drawing.front().left -= Step * forDrawing) <= 0) { *drawing.front().done = t + Step; drawing.pop_front(); }
        while (shows.size() < genDone.size() && genDone[shows.size()] >= 0)
        {
            const double since = shownLast > 0 ? t - shownLast : 16;
            period = period > 0 ? .9 * period + .1 * since : since;
            shownLast = t; iz[shows.size()].shown = t; shows.push_back(t + period / 2);
        }
        t += Step;
    }
    Result r; std::vector<double> gaps;
    const size_t from = size_t(frames) / 6; double sum = 0, error = 0;
    for (size_t i = from; i < size_t(frames); ++i)
    {
        r.latency += (shows[i] - iz[i].begin) / double(size_t(frames) - from);
        gaps.push_back(shows[i] - shows[i - 1]); sum += gaps.back();
        error += std::pow(gaps.back() - (iz[i].begin - iz[i - 1].begin), 2);
        r.ripple += std::pow(iz[i].shown - 2 * iz[i - 1].shown + iz[i - 2].shown, 2);
    }
    const double mean = sum / double(gaps.size());
    for (const double g : gaps) r.late += 1000. * (g > 1.2 * mean) / double(gaps.size());
    std::sort(gaps.begin(), gaps.end());
    r.fps = 1000 / mean; r.p99 = gaps[gaps.size() * 99 / 100]; r.longest = gaps.back();
    r.uneven = std::sqrt(error / double(gaps.size())); r.ripple = std::sqrt(r.ripple / double(gaps.size()));
    r.held = heldSum / k; r.engaged = engaged; r.dropped = dropped; r.iz = iz;
    return r;
}
