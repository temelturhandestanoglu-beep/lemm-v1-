#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>

using namespace DlssNr::Continuity;
struct Feed
{
    Monitor monitor;
    Surface view { 1, 2, 2560, 1440, 26, 34, 0 };
    uint64_t serial = 0, us = 0;
    Action step(unsigned dt, unsigned h = 961, double ms = 5., bool ready = true)
    {
        auto a = monitor.Begin(view, 1707, h, ++serial, us += dt, ms, [=](unsigned, bool) { return ready; });
        monitor.Finish(true);
        return a;
    }
    void run(unsigned dt, unsigned count)
    {
        for (unsigned i = 0; i < count; ++i)
            assert(!step(dt + (i % 3) * 6).keep);
    }
};

int main()
{
    Feed base;
    base.run(16667, 120);
    for (unsigned n = 0; n < 32; ++n)
    {
        auto incomplete = base;
        incomplete.run(33333, n);
        assert(!incomplete.step(33333, 727).keep);
    }
    base.run(33333, 32);
    auto stable = base;
    if (!stable.step(33333, 727).keep)
    {
        std::puts("FAIL: a stale 60 Hz average blocked a cut after 32 verified 30 Hz source intervals");
        return 1;
    }
    auto pressure = base;
    assert(!pressure.step(33333, 727, 32.).keep);
    auto veto = base;
    assert(!veto.step(33333, 727, 5., false).keep);
    auto faster = base;
    assert(!faster.step(16667, 727, 22.).keep);
    base.run(16667, 32);
    assert(base.step(16667, 727).keep);
    std::puts("PASS: 60 to 30 to 60 Hz, no premature entry, GPU and readiness vetoes");

    using S = OutputWatch::State;
    OutputWatch cold;
    for (uint64_t n = 1; n <= 3; ++n)
    {
        const auto missing = cold.Observe(n, n * 100, S::Unavailable);
        assert(!missing.noOutput && !missing.began && !cold.TakeReset(n + 1));
    }
    auto lost = cold.Observe(4, 400, S::Unavailable);
    assert(lost.noOutput && lost.failedMs == 300 && lost.elapsedMs == 300);
    auto missed = cold;
    assert(!missed.TakeReset(6));
    assert(cold.TakeReset(5) && !cold.TakeReset(5));
    for (uint64_t i = 5; i <= 100; ++i)
    {
        const auto r = cold.Observe(i, i * 100, S::Unavailable);
        assert(!r.noOutput && !cold.TakeReset(i + 1));
    }
    auto result = cold.Observe(101, 10100, S::Answer);
    assert(result.resumed && result.calls == 100 && result.elapsedMs == 10000 && result.failedMs == 10000);
    assert(!cold.Observe(102, 10120, S::Answer).resumed);
    OutputWatch gate;
    gate.Observe(1, 0, S::Answer);
    unsigned announcements = 0;
    for (uint64_t j = 2; j <= 102; ++j)
    {
        auto r = gate.Observe(j, j * 20, S::Waiting);
        announcements += r.delayed;
        assert(r.began == (j == 2));
        assert(!r.noOutput && !gate.TakeReset(j + 1));
    }
    assert(announcements == 1);
    for (uint64_t j = 103; j <= 119; ++j)
    {
        auto r = gate.Observe(j, j * 20, S::Unavailable);
        assert(r.noOutput == (j == 116));
        assert(gate.TakeReset(j + 1) == (j == 116));
    }
    result = gate.Observe(120, 2400, S::Answer);
    assert(result.resumed && result.calls == 118 && result.elapsedMs == 2360 && result.failedMs == 340);
    for (int scenario = 0; scenario < 4; ++scenario)
    {
        OutputWatch watch;
        watch.Observe(1, 200, S::Answer);
        for (int j = 2; j <= 5; ++j)
            watch.Observe(j, 100 * j + 200, S::Unavailable);
        if (scenario == 0)
            watch.Observe(6, 800, S::Stopped);
        if (scenario == 1)
            watch.Observe(7, 800, S::Unavailable);
        if (scenario == 2)
            watch.Observe(6, 10, S::Unavailable);
        if (scenario == 3)
            watch.Observe(6, 800, S::Answer);
        assert(!watch.TakeReset(scenario == 1 ? 8 : 7));
    }
    OutputWatch noisy;
    unsigned writes = 0;
    for (unsigned j = 1; j <= 30001; ++j)
    {
        const auto r = noisy.Observe(j, j * 16, j % 2 ? S::Answer : S::Unavailable);
        assert(!r.noOutput && !noisy.TakeReset(j + 1));
        writes += r.began + r.resumed;
    }
    assert(writes == 200);
    std::puts(
        "PASS: cold loss, exact 10 s recovery, pause vs attempts, one reset, cancellation, 30000 alternating calls");

    const Source original { 1, 2, 2560, 1440, 28, 26, 1, false };
    for (unsigned j = 0; j < 9; ++j)
    {
        SourceWatch boundaries;
        assert(!boundaries.Changed(original, 0));
        assert(!boundaries.Changed(original, 249));
        auto changed = original;
        switch (j)
        {
        case 0:
            ++changed.swapchain;
            break;
        case 1:
            ++changed.queue;
            break;
        case 2:
            ++changed.width;
            break;
        case 3:
            ++changed.height;
            break;
        case 4:
            ++changed.displayFormat;
            break;
        case 5:
            ++changed.colourFormat;
            break;
        case 6:
            ++changed.upscaler;
            break;
        case 7:
            changed.post = true;
            break;
        default:
            break;
        }
        const uint64_t now = j == 8 ? 499 : 265;
        assert(boundaries.Changed(changed, now));
        assert(!boundaries.Changed(changed, now + 16));
    }
    std::puts("PASS: 9 source discontinuities including format, upscaler and idle return");
}
