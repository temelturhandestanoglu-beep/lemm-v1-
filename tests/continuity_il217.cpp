#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <limits>

using namespace DlssNr::Continuity;

struct Input
{
    Surface source { 1, 2, 3840, 2160, 10, 34, 0, false, 1, true };
    Monitor monitor;
    uint64_t n = 0, clock = 0;
    unsigned period;
    explicit Input(unsigned step) : period(step) {}

    Action run(unsigned w = 1920, unsigned h = 1080, double cost = 4., bool ready = true,
               double gameMs = 0.)
    {
        clock += period;
        const auto result = monitor.BeginExtent(source, w, h, ++n, clock, cost,
                                                [ready](unsigned oldW, unsigned oldH, bool)
                                                {
                                                    assert(oldW == 1920 && oldH == 1080);
                                                    return ready;
                                                }, { 0, 0, gameMs });
        monitor.Finish(true);
        return result;
    }
};

// A 30/60 FPS change on the cut needs both clocks. It cannot turn a single late frame into
// GPU budget, bypass the rolling veto, or survive loss of a fresh result or a guide.
static void sourceRate()
{
    unsigned trials = 0;
    for (unsigned step : { 16667u, 33333u })
    {
        const unsigned next = 50000 - step;
        const double game = next / 1000.;
        for (unsigned format : { 10u, 26u, 28u, 87u })
        {
            Input initial(step);
            initial.source.format = format;
            for (unsigned i = 0; i < 40; ++i)
                initial.run();
            initial.period = next;
            for (double bad : { 0., 5., 25., 48., step / 1000., std::numeric_limits<double>::infinity(),
                                std::numeric_limits<double>::quiet_NaN() })
            {
                auto t = initial;
                assert(!t.run(1920, 810, 4., true, bad).keep);
            }
            // The engine can rebuild SR in the very frame of the cut. Only subtract
            // a setup entirely inside that interval, then require agreement again.
            for (unsigned setupUs : { 0u, 8000u, 20000u, 38000u })
            {
                auto t = initial;
                const auto before = t.clock;
                t.clock += next + setupUs;
                ContextSetup timing { before + 500, before + 500 + setupUs, game };
                const auto enter = [&](Monitor monitor, ContextSetup observation)
                {
                    return monitor.BeginExtent(t.source, 1920, 810, t.n + 1, t.clock, 4.,
                                               [](auto...) { return true; }, observation);
                };
                if (setupUs)
                    assert(enter(t.monitor, timing).keep);
                else
                    assert(!enter(t.monitor, timing).keep);
                timing.begin = before - 1;
                assert(!enter(t.monitor, timing).keep);
                timing = { before + 500, t.clock + 1, game };
                assert(!enter(t.monitor, timing).keep);
            }
            if (step == 33333)
            {
                // Elapsed time is exactly the old cadence, yet the measured setup hides
                // the switch to 60 Hz. Never admit a pair costing more than its budget.
                auto t = initial;
                ContextSetup timing { t.clock + 100, t.clock + 100 + step - next, game };
                const auto check = t.monitor.BeginExtent(t.source, 1920, 810, t.n + 1, t.clock + step, 8.,
                                                         [](auto...) { return true; }, timing);
                assert(!check.keep);
            }
            auto busy = initial;
            assert(!busy.run(1920, 810, 8., true, game).keep);
            auto recent = initial;
            recent.period = step;
            recent.run(1920, 1080, 8.);
            recent.period = next;
            assert(!recent.run(1920, 810, 4., true, game).keep);
            auto unstable = initial;
            unstable.period = next;
            unstable.run();
            assert(!unstable.run(1920, 810, 4., true, game).keep);
            auto released = initial;
            assert(!released.run(1920, 810, 4., false, game).keep);
            for (unsigned i = 0; i < 2000; ++i)
            {
                auto t = initial;
                const unsigned width = (i & 1) ? 1920 : 1680, height = (i & 1) ? 810 : 945;
                for (unsigned frame = 0; frame < 12; ++frame)
                {
                    t.period = next + (i * 41 + frame * 49) % 601 - 300;
                    const auto a = t.run(width, height, 4., true, frame < 3 ? game : 0.);
                    assert(a.keep && a.reset == (frame == 0));
                    if (frame < 2)
                    {
                        auto unconfirmed = t;
                        const auto lost = unconfirmed.run(width, height, 4., true, 0.);
                        assert(!lost.keep && lost.reset);
                        auto broken = t;
                        broken.monitor.Finish(false);
                        assert(!broken.run(width, height, 4., true, game).keep);
                    }
                    if (frame == 4)
                    {
                        auto late = t;
                        assert(!late.run(width, height, 16.2, true, game).keep);
                        auto changed = t;
                        ++changed.source.format;
                        assert(!changed.run(width, height, 4., true, game).keep);
                    }
                }
                t.period = step;
                const auto back = t.run();
                assert(!back.keep && back.reset && !t.monitor.Keeping());
                ++trials;
            }
        }
    }
    std::printf("PASS continuity_il217: %u dual-clock 30/60 cuts, no spare GPU time or stale confirmations\n", trials);
}

int main()
{
    sourceRate();
    unsigned transitions = 0;
    for (unsigned step : { 16667u, 33333u })
    {
        const double unsafe = .49 * step / 1000.;
        for (unsigned reuse : { 0u, 1u, 2u })
        {
            Input initial(step);
            initial.source.reuse = reuse;
            for (unsigned frame = 0; frame < 33; ++frame)
            {
                auto cold = initial;
                assert(!cold.run(1680, 945).keep);
                assert(!initial.run().keep);
            }
            auto normal = initial;
            normal.source.interleavedPair = false;
            assert(!normal.run(1680, 945).keep);
            auto changes = initial;
            changes.source.displayMotion = true;
            assert(!changes.run(1680, 945).keep);
            auto busy = initial;
            assert(!busy.run(1680, 945, unsafe).keep);
            auto recent = initial;
            recent.run(1920, 1080, unsafe);
            for (unsigned age = 0; age < 31; ++age)
            {
                auto trial = recent;
                auto edge = trial.run(1680, 945);
                assert(!edge.keep && !std::strcmp(edge.reason, "recent-gpu-load"));
                recent.run();
            }
            assert(recent.run(1680, 945).keep);
            for (unsigned i = 0; i < 4000; ++i)
            {
                auto t = initial;
                const unsigned width = i % 3 == 0 ? 1920 : i % 3 == 1 ? 1680 : 1440;
                const unsigned height = i % 3 == 0 ? 810 : i % 3 == 1 ? 945 : 1080;
                assert(!t.monitor.Keeping());
                const auto start = t.run(width, height);
                assert(start.keep && start.reset && t.monitor.Keeping());
                // RetryNormal can deliver a regular frame after the bridge approved a crop.
                auto retried = t;
                retried.monitor = {};
                retried.monitor.Finish(true);
                assert(!retried.monitor.Keeping());
                // The first paired job can cost double. Do not double that sample again.
                auto steady = t.run(width, height, unsafe);
                assert(steady.keep && !steady.reset && t.monitor.Keeping());
                for (unsigned j = 0; j < i % 5; ++j)
                {
                    auto next = t.run(width, height);
                    assert(next.keep && !next.reset);
                }
                auto retired = t;
                const auto dropped = retired.run(width, height, 4., false);
                assert(!dropped.keep && dropped.reset);
                auto broken = t;
                broken.monitor.Finish(false);
                const auto loss = broken.run(width, height);
                assert(!loss.keep && loss.reset);
                const auto leave = t.run();
                assert(!leave.keep && leave.reset && !t.monitor.Keeping());
                ++transitions;
            }
        }
    }
    std::printf("PASS continuity_il217: %u pair cuts, restore, GPU headroom, source changes and lost answers\n",
                transitions);
}
