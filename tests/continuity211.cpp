#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include <cassert>
#include <cstdio>
#include <limits>

using namespace DlssNr::Continuity;
struct Stream
{
    Surface view { 1, 2, 2560, 1440, 26, 34, 0 };
    Monitor monitor;
    uint64_t call = 0, us = 100000;
    unsigned step = 16667, entries = 0;
    Action feed(unsigned h, unsigned dt = 0, double cost = 5., bool ready = true, bool complete = true,
                unsigned setup = 0)
    {
        us += (dt ? dt : step) + setup;
        auto check = [&](unsigned capacity, bool entering)
        {
            assert(capacity == 961);
            entries += entering;
            return ready;
        };
        ContextSetup timing {};
        if (setup)
            timing = { us - setup - 1000, us - 1000, step / 1000. };
        auto a = monitor.Begin(view, 1707, h, ++call, us, cost, check, timing);
        monitor.Finish(complete);
        return a;
    }
    void warm(int count = 33)
    {
        for (int i = 0; i < count; ++i)
            assert(!feed(961).keep);
    }
};

int main()
{
    for (unsigned step : { 16667u, 33333u })
    {
        Stream s;
        s.step = step;
        s.warm();
        for (int j = 0; j < 6; ++j)
        {
            const auto a = s.feed(727);
            assert(a.keep && a.reset == (j == 0));
        }
        const auto back = s.feed(961);
        assert(!back.keep && back.reset);
        s.warm(2);
        const auto again = s.feed(727);
        if (!again.keep || !again.reset || again.capacityHeight != 961 || s.entries != 2)
        {
            std::printf("FAIL: compatible second cut after 6 cropped and 3 restored calls lost its network (%s)\n",
                        again.reason);
            return 1;
        }
        assert(s.feed(961).reset);
        assert(!s.feed(727).keep); // No chain of exceptions for an alternating stream.
    }
    Stream original;
    original.warm();
    Stream setup = original;
    assert(setup.feed(727, 0, 5., true, true, 35370).keep);
    assert(setup.feed(961, 0, 5., true, true, 35370).reset);
    assert(setup.feed(727, 0, 5., true, true, 35370).keep);
    assert(original.feed(727).keep);
    for (int j = 0; j < 16; ++j)
    {
        Stream s = original;
        if (j == 0)
            s.monitor.Finish(false);
        if (j == 1)
            ++s.view.queue;
        if (j == 2)
            ++s.call;
        if (j == 3)
            s.feed(727, 21000); // Even tolerated pressure inside a cut must veto fast re-entry.
        if (j == 4)
            s.feed(727, 16667, 6.5);
        if (j == 5)
            for (int i = 0; i < 8; ++i)
                s.feed(727);
        s.feed(961, j == 6 ? 32000 : 16667, j == 7 ? 16.6 : 5., true, j != 8);
        if (j == 9)
            s.warm(11);
        if (j == 10)
            s.feed(961, 16667, std::numeric_limits<double>::quiet_NaN());
        if (j == 11)
            s.view.foveation = 1;
        if (j == 12)
            s.feed(961, 11000);
        assert(!s.feed(j == 13 ? 799 : 727, j == 14 ? 33333 : 16667, 5., j != 15).keep);
    }
    Stream slow;
    slow.step = 60000;
    slow.warm();
    for (int j = 0; j < 8; ++j)
        assert(slow.feed(727).keep);
    assert(slow.feed(961).reset);
    assert(!slow.feed(727).keep); // More than half a second since entry.
    Stream stable = original;
    assert(stable.feed(961).reset);
    stable.warm(32);
    assert(stable.feed(799).keep); // No shape restriction after a new, complete window.
    std::puts("PASS: bounded 30/60 Hz re-entry, fresh preflight, 16 vetoes, time limit, normal re-arm");

    using Event = GapTrace::Event;
    GapTrace gaps;
    uint64_t skipped = 0;
    for (int j = 1; j < 500; ++j)
        assert(gaps.Observe(j, false, skipped) == Event::Quiet);
    assert(gaps.Observe(500, true, skipped) == Event::Quiet);
    assert(gaps.Observe(501, false, skipped) == Event::Missing && skipped == 1);
    assert(gaps.Observe(502, false, skipped) == Event::Quiet);
    assert(gaps.Observe(503, true, skipped) == Event::Recovered && skipped == 2);
    for (int j = 504; j < 801; ++j)
        assert(gaps.Observe(j, false, skipped) == Event::Quiet);
    assert(gaps.Observe(801, false, skipped) == Event::Missing && skipped == 298);
    assert(gaps.Observe(802, true, skipped) == Event::Recovered && skipped == 298);
    int events = 0;
    for (int j = 803; j <= 30802; ++j)
        events += gaps.Observe(j, j % 2 == 0, skipped) != Event::Quiet;
    assert(events == 200);
    assert(gaps.Observe(30803, false, skipped) == Event::Quiet);
    assert(gaps.Observe(30805, true, skipped) == Event::Quiet);
    GapTrace interrupted;
    assert(interrupted.Observe(1, true, skipped) == Event::Quiet);
    assert(interrupted.Observe(2, false, skipped) == Event::Missing);
    assert(interrupted.Observe(4, true, skipped) == Event::Quiet);
    std::puts("PASS: pre-SR startup, missed/recovered calls, sustained loss, 30000 alternating calls, serial gap");
}
