#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <random>

using namespace DlssNr::Continuity;

struct Size
{
    uint32_t w, h;
};

constexpr Size full { 1920, 1080 }, vertical { 1920, 828 }, horizontal { 1472, 1080 }, scaled { 1680, 945 };
constexpr Size cuts[] { horizontal, scaled, vertical };

struct Stream
{
    Monitor monitor;
    Surface surface { 1, 2, 3840, 2160, 10, 34, 0 };
    uint64_t serial = 0, us = 100000;
    uint32_t step = 16667, entries = 0, checks = 0;

    Action feed(Size size, uint32_t dt = 0, double gpu = 6., bool ready = true, uint32_t setup = 0, bool legacy = false)
    {
        ++serial;
        us += (dt ? dt : step) + setup;
        auto check = [&](uint32_t width, uint32_t height, bool entry)
        {
            assert(width == full.w && height == full.h);
            ++checks;
            entries += entry;
            return ready;
        };
        ContextSetup timing {};
        if (setup)
            timing = { us - setup - 1000, us - 1000, step / 1000. };
        auto result = legacy ? monitor.Begin(
                                   surface, size.w, size.h, serial, us, gpu,
                                   [&](uint32_t h, bool entering) { return check(full.w, h, entering); }, timing)
                             : monitor.BeginExtent(surface, size.w, size.h, serial, us, gpu, check, timing);
        if (result.keep)
        {
            assert(result.capacityHeight == full.h && (legacy || result.capacityWidth == full.w));
            assert(ready);
        }
        else
            assert(!result.capacityHeight && !result.capacityWidth);
        monitor.Finish(true);
        return result;
    }
    void warm(unsigned count = 33, bool legacy = false)
    {
        for (unsigned i = 0; i < count; ++i)
            assert(!feed(full, 0, 6., true, 0, legacy).keep);
    }
};

static void geometry()
{
    assert(FitsExtent(200, 100, 300, 100) && !FitsExtent(199, 100, 300, 100));
    assert(FitsExtent(291, 100, 300, 100) && !FitsExtent(292, 100, 300, 100));
    assert(FitsExtent(100, 200, 100, 300) && !FitsExtent(100, 199, 100, 300));
    assert(FitsExtent(97, 97, 100, 100) && !FitsExtent(98, 98, 100, 100));
    assert(FitsExtent(82, 82, 100, 100) && !FitsExtent(81, 81, 100, 100));
    assert(FitsExtent(90, 89, 100, 100) && !FitsExtent(90, 88, 100, 100));
    assert(FitsExtent(1707, 961, 1920, 1080));
    assert(!FitsExtent(0, 1024, 1920, 1080) && !FitsExtent(1920, 0, 1920, 1080));
    assert(!FitsExtent(1921, 1080, 1920, 1080) && !FitsExtent(1920, 1081, 1920, 1080));
    assert(!FitsExtent(1, 1, UINT32_MAX, UINT32_MAX) && !FitsExtent(UINT32_MAX, 99, 100, 100));
    assert(!FitsExtent(1920, 1080, 1920, 1080));
    assert(!FitsExtent(1919, 1080, 1920, 1080) && !FitsExtent(1920, 1079, 1920, 1080));
    assert(!FitsExtent(1920, 1080, 3840, 2160) && !FitsExtent(1680, 1060, 1920, 1080));
    assert(!FitsExtent(16384, 15000, 16385, 16384) && !FitsExtent(15000, 16384, 16384, 16385));
    assert(FitsExtent(15000, 15000, 16384, 16384));
    struct Grid
    {
        uint32_t workWidth, workHeight;
        bool active = true;
        bool Active() const { return active; }
    };
    const Grid anchor { 1920, 1080 };
    assert(CompatibleExtentGrid(Grid { 1680, 945 }, anchor));
    assert(!CompatibleExtentGrid(Grid { 1680, 945, false }, anchor));
    assert(!CompatibleExtentGrid(Grid { 1600, 1080 }, Grid { 1920, 1080, false }));
    assert(!CompatibleExtentGrid(Grid { 1200, 740 }, anchor));
    assert(!CompatibleGrid(Grid { 1680, 945 }, anchor));
}

static void changes()
{
    for (unsigned rate : { 16667u, 33333u })
    {
        Stream base;
        base.step = rate;
        base.warm(32);
        for (auto cut : cuts)
        {
            auto early = base;
            assert(!early.feed(cut).keep);
        }
        base.warm(1);
        for (auto cut : cuts)
        {
            auto s = base;
            // A new source rate is learned only from 32 full, stable intervals.
            s.step = rate == 16667 ? 33333 : 16667;
            for (unsigned count = 0; count < 32; ++count)
            {
                auto incomplete = s;
                assert(!incomplete.feed(cut).keep);
                s.warm(1);
            }
            assert(s.feed(cut).keep);
            s = base;
            auto first = s.feed(cut);
            assert(first.keep && first.reset);
            assert(s.feed(cut).keep && s.entries == 1);
            auto back = s.feed(full);
            assert(!back.keep && back.reset);
            auto again = s.feed(cut);
            assert(again.keep && again.reset && s.entries == 2);
            assert(s.feed(full).reset && !s.feed(cut).keep);
            s = base;
            assert(s.feed(cut, 0, 6., true, 35370).keep);
            assert(s.feed(full, 0, 6., true, 35370).reset);
            assert(!s.feed(cut, rate * 2).keep);
            for (int fault = 0; fault < 11; ++fault)
            {
                s = base;
                if (fault == 0)
                    ++s.serial;
                if (fault == 1)
                    ++s.surface.queue;
                if (fault == 2)
                    ++s.surface.format;
                if (fault == 3)
                    s.monitor.Finish(false);
                if (fault == 4)
                    s.feed(full, 0, 50.);
                const double gpu = fault == 5 ? 50. : fault == 6 ? std::numeric_limits<double>::quiet_NaN() : 6.;
                const uint32_t elapsed = fault == 7 ? 1 : fault == 8 ? rate * 2 : fault == 9 ? 100001 : rate;
                assert(!s.feed(cut, elapsed, gpu, fault != 10).keep);
                assert(s.checks == unsigned(fault == 10));
            }
            s = base;
            assert(s.feed(cut).keep);
            assert(s.feed(cut, rate * 3 / 2).keep);
            assert(s.feed(cut, rate * 3 / 2).keep);
            auto pressure = s.feed(cut, rate * 3 / 2);
            assert(!pressure.keep && pressure.reset);
            s = base;
            assert(s.feed(cut).keep);
            const auto bad = s.feed(cut, 0, 6., false);
            assert(!bad.keep && bad.reset);
        }
        for (auto other : { Size { 1473, 1080 }, Size { 1680, 945 }, Size { 1920, 828 } })
        {
            auto s = base;
            assert(s.feed(horizontal).keep);
            auto wrong = s.feed(other);
            assert(!wrong.keep && wrong.reset);
            s = base;
            assert(s.feed(horizontal).keep);
            assert(s.feed(full).reset);
            assert(!s.feed(other).keep);
        }
        auto s = base;
        assert(s.feed(scaled).keep);
        auto shift = s.feed({ scaled.w + 1, scaled.h });
        assert(!shift.keep && shift.reset);
        s = base;
        assert(s.feed(scaled).keep && s.feed(full).reset);
        assert(!s.feed({ scaled.w + 1, scaled.h }).keep);
        s = base;
        assert(s.feed(horizontal).keep);
        const auto off = s.feed(horizontal, 0, 6., true, 0, true);
        assert(!off.keep && off.reset);
        s = {};
        s.step = rate;
        s.warm(33, true);
        auto enabled = s;
        assert(!enabled.feed(horizontal).keep);
        auto old = s;
        assert(!old.feed(horizontal, 0, 6., true, 0, true).keep);
        assert(s.feed(vertical, 0, 6., true, 0, true).keep);
    }
}

static void stress()
{
    std::mt19937 rand(217);
    unsigned accepted = 0;
    for (unsigned rate : { 16667u, 33333u })
    {
        Stream base;
        base.step = rate;
        base.warm(96);
        for (unsigned i = 0; i < 50000; ++i)
        {
            const auto cut = cuts[i % 3];
            auto s = base;
            const bool ok = (rand() % 4) != 0;
            auto first = s.feed(cut, rate + rand() % 401 - 200, 6., ok);
            assert(first.keep == ok);
            if (!ok)
                continue;
            ++accepted;
            for (unsigned j = 0; j < 12; ++j)
            {
                auto during = s.feed(cut, rate + rand() % 401 - 200);
                assert(during.keep && !during.reset);
            }
            auto back = s.feed(full);
            assert(back.reset && !back.keep && s.entries == 1 && s.checks == 13);
        }
    }
    std::printf("PASS 100000 mixed 30/60 Hz transitions, %u admitted, jitter, pressure, extent and recovery\n",
                accepted);
}

// A two-axis resolution change can persist for the rest of the session. Always
// hand it back to ordinary DRS, including after a short re-entry or a missed frame.
static void sustainedResize()
{
    for (uint32_t step : { 33333u, 16667u, 10000u })
    {
        Stream s;
        s.step = step;
        s.warm();
        assert(s.feed(scaled).keep);
        assert(s.feed(full).reset);
        assert(s.feed(scaled).keep);
        const auto start = s.us;
        while (s.us + step < start + 30'000'000u)
            assert(s.feed(scaled).keep);
        const auto calls = s.checks;
        auto end = s.feed(scaled);
        assert(!end.keep && end.reset && s.checks == calls);
        for (int i = 0; i < 10000; ++i)
            assert(!s.feed(scaled).keep);
        assert(s.checks == calls);
    }
    std::puts("PASS long resize: 30/60/100 Hz, bounded retention, no renewed hold at the same size");
}

int main()
{
    geometry();
    changes();
    stress();
    sustainedResize();
}
