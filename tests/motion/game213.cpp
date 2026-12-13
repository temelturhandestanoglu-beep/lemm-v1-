// GPL-3.0. Deterministic clock, blinded order and recovery tests, no game needed.
#include "../../OptiScaler/dlssnr/amd/GameTrial.h"
#include "../../OptiScaler/dlssnr/amd/MotionWindow.h"
#include "../../OptiScaler/dlssnr/amd/SdrSchedule.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iostream>
int main()
{
    using namespace Game213;
    // The observed WaW 3x case has no explicit count and generates two frames.
    assert(LemmyMotion::EligibleEdge(true, true, false, 2, std::nullopt));
    assert(!LemmyMotion::EligibleEdge(true, true, false, 2, 1));
    assert(!LemmyMotion::EligibleEdge(true, true, true, 2, std::nullopt));
    assert(!LemmyMotion::EligibleEdge(true, false, false, 2, std::nullopt));
    for (unsigned n = 0; n <= 8; ++n)
    {
        assert(LemmyMotion::EligibleEdge(true, true, false, n, std::nullopt) == (n >= 1 && n <= 5));
        for (int wanted = 1; wanted <= 8; ++wanted)
            assert(LemmyMotion::EligibleEdge(true, true, false, n, wanted) == (n <= 5 && int(n) == wanted));
    }
    // Keep old passive deadlines outside the trial. In the trial, the first request
    // occurs within the initial 15 seconds and subsequent ones are 30 seconds apart.
    LemmySdr::Schedule meter { true, 15000, false };
    assert(!meter.Due(9000, true) && meter.Due(15000, true) && !meter.Due(9000, false, true));
    assert(meter.Due(9000, true, true));
    meter.Recorded(9000);
    assert(!meter.Due(99000, true, true));
    meter.pending = false;
    assert(!meter.Due(188999, true) && meter.Due(189000, true));
    meter = { true, 15000, false };
    unsigned checkpoints = 0;
    std::ofstream log("session.log");
    int summaries = 0, valid = 0, editsSeen = 0, resets = 0, marks = 0;
    auto emit = [&](const std::string& row)
    {
        log << row << std::endl;
        if (row.starts_with("LemmyTest edit"))
            ++editsSeen;
        if (row.starts_with("LemmyTest context"))
            ++resets;
        if (row.starts_with("LemmyTest mark"))
        {
            ++marks;
            valid += row.find("valid=1") != std::string::npos;
        }
        if (row.starts_with("LemmyTest checkpoint"))
        {
            ++checkpoints;
            assert(row.find(" sdr_read=") != std::string::npos);
            assert(row.find(" hud_ok=") != std::string::npos && row.find(" edge_ok=") != std::string::npos);
        }
        if (row.starts_with("LemmyTest summary"))
        {
            ++summaries;
            std::ifstream f("session.log");
            std::string last, line;
            while (std::getline(f, line))
                last = line;
            assert(last == row && row.find(" ms=160000.") != std::string::npos);
        }
    };
    Session s;
    s.Start(2718, "fixture=1", emit);
    std::string order = s.order;
    for (size_t i = 0; i < 8; ++i)
    {
        assert(std::count(order.begin(), order.end(), order[i]) == 2);
        if (i)
            assert(order[i - 1] != order[i]);
    }
    Frame f;
    f.motion = { true, true, 0, 0 };
    f.context = 10;
    f.shown = 3;
    auto step = [&]()
    {
        f.now += 20;
        return s.Tick(f, emit);
    };
    for (int i = 0; i < 30; ++i)
        step();
    f.generated = true;
    f.menu = true;
    step();
    step();
    f.menu = false;
    f.foreground = false;
    step();
    step();
    f.foreground = true;
    f.motion.live = false;
    step();
    step();
    f.motion.live = true;
    f.reset = true;
    step();
    step();
    assert(!s.stats.ms);
    f.reset = false;
    f.mark = true;
    step();
    f.mark = false;
    f.edited = 1;
    step();
    f.edited = 0;
    f.context = 11;
    step();
    assert(s.stats.ms == 20 && s.stats.contexts == 1 && s.stats.edited == 1);
    unsigned samples = 0, frames = 0;
    auto t = std::chrono::steady_clock::now();
    while (s.On() && frames < 70000)
    {
        ++frames;
        f.edge = s.Edge();
        f.hud = s.Hud();
        f.motion.x = s.stats.ms < 6000 ? 30.f : -30.f;
        f.mark = s.stats.ms == 6000;
        step();
        if (f.mark)
            assert(s.reversed && s.wasFast);
        if (s.SdrDue())
        {
            auto now = uint64_t(f.now) + 3940;
            if (samples == 0)
                assert(now < 15000);
            assert(!meter.Due(now, true));
            assert(meter.Due(now, true, s.SdrDue()));
            meter.Recorded(now);
            assert(!meter.Due(now, true, true));
            s.SdrSent();
            ++samples;
            meter.pending = false;
            ++s.stats.sdrRead;
        }
    }
    auto us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t).count();
    assert(s.done && s.Mode() == 'A' && !blind && notice == 2 && summaries == 8 && valid == 8 && marks == 9 &&
           samples == 48 && checkpoints == 80 && editsSeen == 1 && resets == 1);
    std::cout << "controller OK order=" << order << " blocks=" << summaries << " samples=" << samples
              << " checkpoints=" << checkpoints << " marks=" << valid << " ticks=" << frames
              << " us/tick=" << us / frames << std::endl;
}
