#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <random>

using namespace DlssNr::Continuity;
struct Run
{
    Monitor guard;
    Surface surface { 1, 2, 3840, 2160, 26, 34, 0 };
    uint64_t frame = 0, us = 0;
    Action next(uint32_t height, unsigned dt = 16667, double cost = 8., bool ready = true, bool delivered = true)
    {
        auto a = guard.Begin(surface, 2239, height, ++frame, us += dt, cost, [=](uint32_t, bool) { return ready; });
        guard.Finish(delivered);
        return a;
    }
    void warm()
    {
        for (int i = 0; i < 33; ++i)
            assert(!next(1343).keep);
    }
};

int main()
{
    constexpr uint64_t MiB = 1ull << 20;
    assert(!Budget(0, 16000 * MiB, 0));
    assert(!Budget(1, 0, 0));
    assert(Budget(14336 * MiB, 16000 * MiB, 0));
    assert(!Budget(14336 * MiB + 1, 16000 * MiB, 0));
    assert(!Budget(14336 * MiB, 16000 * MiB, 15999 * MiB));
    assert(!Budget(UINT64_MAX, UINT64_MAX, 0));
    assert(!Fits(2239, 1343, 2239, 1343));
    assert(!Fits(2238, 1023, 2239, 1343));
    assert(!Fits(0, 0, 0, 0));
    assert(!Fits(1, UINT32_MAX, 1, UINT32_MAX));
    assert(Fits(10, 200, 10, 300) && !Fits(10, 199, 10, 300));
    assert(Fits(10, 291, 10, 300) && !Fits(10, 292, 10, 300));
    struct Grid
    {
        uint32_t workWidth, workHeight;
        bool active = true;
        bool Active() const { return active; }
    };
    assert(CompatibleGrid(Grid { 2239, 1023 }, Grid { 2239, 1343 }));
    assert(!CompatibleGrid(Grid { 1855, 767 }, Grid { 1919, 1088 }));
    assert(!CompatibleGrid(Grid { 2880, 639 }, Grid { 2880, 960 }));
    assert(!CompatibleGrid(Grid { 2239, 1023, false }, Grid { 2239, 1343 }));
    assert(!CompatibleGrid(Grid { 2239, 1023 }, Grid { 2239, 1343, false }));
    Run warm;
    warm.warm();
    auto cut = warm.next(1023);
    assert(cut.keep && cut.reset && cut.capacityHeight == 1343);
    for (int i = 0; i < 200000; ++i)
    {
        const auto a = warm.next(1023);
        assert(a.keep && !a.reset && a.capacityHeight == 1343);
    }
    for (int i = 0; i < 15; ++i)
    {
        Run r = warm;
        switch (i)
        {
        case 0: r.surface.swapchain++; break;
        case 1: r.surface.queue++; break;
        case 2: r.surface.width--; break;
        case 3: r.surface.height--; break;
        case 4: r.surface.format++; break;
        case 5: r.surface.motion++; break;
        case 6: r.surface.foveation++; break;
        case 7: r.frame++; break;
        case 8: r.guard.Finish(false); break;
        default: break;
        }
        auto a = r.next(i == 9 ? 1343 : i == 10 ? 1019 : 1023, i == 11 ? 300000 : 16667,
                        i == 12 ? 30. : i == 13 ? std::numeric_limits<double>::quiet_NaN() : 8., i != 14);
        assert(!a.keep && a.reset);
        assert(!r.next(1023).keep);
    }
    for (int i = 0; i < 32; ++i)
    {
        Run r;
        for (int j = 0; j <= i; ++j)
            assert(!r.next(1343).keep);
        assert(!r.next(1023).keep);
    }
    Run busy;
    for (int j = 0; j < 300; ++j)
        assert(!busy.next(1343, 16667, 16.2).keep);
    assert(!busy.next(1023).keep);
    assert(warm.next(1023, 19000).keep && warm.next(1023, 19000).keep);
    assert(!warm.next(1023, 19000).keep);
    // A single late model sample must veto entry even if the average is low. It expires
    // exactly after 32 newer observations. A slower frame cap is not spare GPU time.
    for (int age = 0; age <= 64; ++age)
    {
        Run r;
        for (int j = 0; j < 96; ++j)
            assert(!r.next(1343, 16667, j + age == 96 ? 16.4 : 6.).keep);
        assert(r.next(1023, 16667, age == 0 ? 24. : 6.).keep == (age >= 32));
    }
    for (unsigned dt : { 1u, 1000u, 19000u, 33333u, 49000u, 110000u, 250000u })
    {
        Run r;
        r.warm();
        assert(!r.next(1023, dt).keep);
    }
    // 30 base FPS at a fixed 2x display multiplier still feeds 30 *source* samples per second.
    // Exercise 600 virtual cuts at a steady source rate, plus a separate rate change for each.
    for (int cycle = 0; cycle < 600; ++cycle)
    {
        Run stable, changed;
        for (int j = 0; j < 90; ++j)
        {
            assert(!stable.next(1343, 33333 + (j % 3 == 0), 19.).keep);
            assert(!changed.next(1343, 16667, 8.).keep);
        }
        assert(!changed.next(1023, 33333, 8.).keep);
        auto first = stable.next(1023, 33333, 19.);
        assert(first.keep && first.reset && first.capacityHeight == 1343);
        for (int j = 1; j < 90; ++j)
        {
            auto during = stable.next(1023, 33333 + (j % 3 == 0), 19.);
            assert(during.keep && !during.reset);
        }
        auto back = stable.next(1343, 33333, 19.);
        assert(!back.keep && back.reset);
        assert(!stable.next(1343, 33333, 19.).reset);
    }
    std::puts("PASS: 600 steady 30 FPS source cuts (54000 frames), 600 separate 60-to-30 rate changes");
    Run pressure;
    pressure.warm();
    assert(pressure.next(1023).keep);
    assert(!pressure.next(1023, 16667, 16.1).keep);
    for (int i = 0; i < 200; ++i)
        assert(!pressure.next(1023).keep);
    std::mt19937 rand(217);
    int accepted = 0;
    for (int i = 0; i < 100000; ++i)
    {
        Run r;
        r.warm();
        const auto h = uint32_t(rand() % 1500);
        const bool ready = rand() % 4 != 0;
        const auto a = r.next(h, 16667, 8., ready);
        assert(a.keep == (ready && h >= 896 && h <= 1302));
        accepted += a.keep;
    }
    std::printf("PASS: 200000 retained frames, 100000 transitions, %d accepted, 15 exit conditions\n", accepted);
}
