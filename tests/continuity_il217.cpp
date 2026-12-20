#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>
#include <cstring>

using namespace DlssNr::Continuity;

struct Input
{
    Surface source { 1, 2, 3840, 2160, 10, 34, 0, false, 1, true };
    Monitor monitor;
    uint64_t n = 0, clock = 0;
    unsigned period;
    explicit Input(unsigned step) : period(step) {}

    Action run(unsigned w = 1920, unsigned h = 1080, double cost = 4., bool ready = true)
    {
        clock += period;
        const auto result = monitor.BeginExtent(source, w, h, ++n, clock, cost,
                                                [ready](unsigned oldW, unsigned oldH, bool)
                                                {
                                                    assert(oldW == 1920 && oldH == 1080);
                                                    return ready;
                                                });
        monitor.Finish(true);
        return result;
    }
};

int main()
{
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
