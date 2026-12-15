#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <thread>
#include <string_view>
#include <random>

using namespace DlssNr::Continuity;
struct Trace
{
    Monitor monitor;
    Surface view { 1, 2, 2560, 1440, 26, 34, 0 };
    uint64_t frame = 0, now = 100000;
    Action feed(unsigned h, unsigned dt, unsigned buildUs = 0, double gameMs = 0, double cost = 4.99, bool ready = true,
                bool complete = true)
    {
        now += dt;
        auto check = [=](unsigned capacity, bool)
        {
            assert(capacity == 961);
            return ready;
        };
#ifdef OLD_GATE
        (void) buildUs;
        (void) gameMs;
        auto action = monitor.Begin(view, 1707, h, ++frame, now, cost, check);
#else
        ContextSetup setup {};
        if (buildUs)
            setup = { now - buildUs - 1000, now - 1000, gameMs };
        auto action = monitor.Begin(view, 1707, h, ++frame, now, cost, check, setup);
#endif
        monitor.Finish(complete);
        return action;
    }
    void warm(unsigned dt = 16667, int count = 64)
    {
        for (int j = 0; j < count; ++j)
            assert(!feed(961, dt).keep);
    }
};

int main()
{
    Trace warm;
    warm.warm();
    // Logged EXODUS geometry and context build. Cadence and GPU samples are synthetic.
    Trace r = warm;
    auto first = r.feed(727, 52037, 35370, 16.667);
    if (!first.keep || !first.reset || first.capacityHeight != 961)
    {
        std::puts("FAIL: a 35.370 ms context build vetoed a valid 1707x961 to 1707x727 cut");
        return 1;
    }
#ifndef OLD_GATE
    assert(std::string_view(first.reason) == "measured-ffx-setup");
    assert(std::abs(first.intervalMs - 52.037) < .0001 && std::abs(first.limitMs - 18.50036) < .0001);
    TransitionTrace diagnostic;
    uint64_t missing = 0;
    assert(!diagnostic.Begin(false, true, 1) && !diagnostic.Result(1, missing));
    assert(diagnostic.Begin(true, true, 2) && diagnostic.Result(2, missing) && missing == 0);
    int writes = 0;
    for (uint64_t i = 3; i <= 30002; ++i)
    {
        writes += diagnostic.Begin(true, i % 2 == 0, i);
        if (diagnostic.Result(i, missing))
            assert(!missing);
    }
    assert(writes == 100);
    assert(diagnostic.Begin(true, true, 31000));
    assert(!diagnostic.Begin(true, true, 31001));
    assert(diagnostic.Result(31011, missing) && missing == 11);
    assert(!diagnostic.Result(31012, missing));
    assert(diagnostic.Begin(true, true, 32000));
    assert(!diagnostic.Begin(false, false, 32001) && !diagnostic.Result(32002, missing));
    std::puts("PASS NR diagnostic: disabled, same call, 11 missed calls, 30000 alternating extents, cancellation");
    assert((!ContextSetup { 1000, 3000, 16.667 }.Explains(2000, 4000, 18.5)));
    assert((!ContextSetup { 2000, 5000, 16.667 }.Explains(1000, 4000, 18.5)));
    for (int j = 0; j < 600; ++j)
        assert(r.feed(727, 16667).keep);
    auto back = r.feed(961, 54000, 37333, 16.667);
    assert(back.reset && !back.keep);
    assert(!r.feed(961, 16667).reset);
    for (double ms :
         { 0., -1., 33.333, 100., std::numeric_limits<double>::quiet_NaN(), std::numeric_limits<double>::infinity() })
    {
        auto bad = warm;
        assert(!bad.feed(727, 52037, 35370, ms).keep);
    }
    for (unsigned dt : { 33333u, 66666u, 102000u, 150000u, 280000u })
    {
        auto bad = warm;
        assert(!bad.feed(727, dt, 35370, 16.667).keep);
    }
    for (int i = 0; i < 12; ++i)
    {
        auto bad = warm;
        if (i == 0)
            bad.view.swapchain++;
        if (i == 1)
            bad.view.queue++;
        if (i == 2)
            bad.view.width++;
        if (i == 3)
            bad.view.height++;
        if (i == 4)
            bad.view.motion++;
        if (i == 5)
            bad.view.format++;
        if (i == 6)
            bad.view.foveation++;
        if (i == 7)
            bad.frame++;
        if (i == 8)
            bad.monitor.Finish(false);
        if (i == 9)
            bad.feed(961, 16667, 0, 0, 16.6);
        assert(!bad.feed(727, 52037, 35370, 16.667, i == 10 ? 17. : 4.99, i != 11).keep);
    }
    Trace young;
    young.warm(16667, 32);
    assert(!young.feed(727, 52037, 35370, 16.667).keep);
    Trace down = warm;
    assert(!down.feed(727, 33333).keep);
    Trace partial = warm;
    assert(!partial.feed(727, 60000, 35370, 16.667).keep);
    Trace pressure = warm;
    assert(pressure.feed(727, 52037, 35370, 16.667).keep);
    for (int i = 0; i < 3; ++i)
        pressure.feed(727, 33333, 16666, 16.667);
    assert(!pressure.feed(727, 16667).keep);
    Trace steady30;
    steady30.warm(33333);
    assert(steady30.feed(727, 68703, 35370, 33.333).keep);
    assert(steady30.feed(727, 33333).keep);
    int p = 0, q = 1;
    ContextSetup info { 100, 200, 16.667 };
    {
        SetupScope own(&p, info);
        assert(!SetupScope::Take(&q).end);
        std::thread other([&] { assert(!SetupScope::Take(&p).end); });
        other.join();
        {
            SetupScope nested(&q, info);
            assert(!SetupScope::Take(&p).end);
            assert(SetupScope::Take(&q).end == 200);
        }
        assert(SetupScope::Take(&p).end == 200);
        assert(!SetupScope::Take(&p).end);
    }
    assert(!SetupScope::Take(&p).end);
    std::mt19937 gen(210);
    for (int i = 0; i < 100000; ++i)
    {
        unsigned build = 3000 + gen() % 55000;
        auto stable = warm, slower = warm, unrelated = warm;
        assert(stable.feed(727, 16667 + build, build, 16.667).keep);
        assert(!slower.feed(727, 33333 + build, build, 33.333).keep);
        assert(!unrelated.feed(727, 16667 + build).keep);
    }
    std::puts("PASS EXODUS 1707x961 -> 727 -> 961, 30/60 base, scope, stale/invalid samples, 300000 timing cases");
#endif
}
