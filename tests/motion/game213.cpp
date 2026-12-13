// GPL-3.0. Deterministic clock, blinded order and recovery tests, no game needed.
#include "../../OptiScaler/dlssnr/amd/GameTrial.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iostream>
int main()
{
    using namespace Game213;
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
    f.shown = 2;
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
            s.SdrSent();
            ++samples;
        }
    }
    auto us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t).count();
    assert(s.done && s.Mode() == 'A' && !blind && notice == 2 && summaries == 8 && valid == 8 && marks == 9 &&
           samples == 48 && editsSeen == 1 && resets == 1);
    std::cout << "controller OK order=" << order << " blocks=" << summaries << " samples=" << samples
              << " marks=" << valid << " ticks=" << frames << " us/tick=" << us / frames << std::endl;
}
