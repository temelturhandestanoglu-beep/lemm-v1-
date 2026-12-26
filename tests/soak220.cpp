// Deterministic event replay, not wall-clock gaming. No threads, device or shader emulation.
#include "../OptiScaler/dlssnr/amd/FrameReferences216.h"
#include "../OptiScaler/dlssnr/amd/SceneSdr.h"
#include "../OptiScaler/dlssnr/amd/Trace220.h"
#include "../OptiScaler/dlssnr/backend/Continuity.h"
#include "../tools/dx9-x86/Latency219.h"
#include <cassert>
#include <cstdio>

struct Texture
{
    uint64_t stamp = 0;
    const uint64_t* Get() const { return &stamp; }
    void Reset() { stamp = 0; }
};
struct SourceFrame
{
    uint64_t currentId, sourceId;
    unsigned age;
    bool valid;
};

int main()
{
    using namespace DlssNr::Trace220;
    using DlssNr::Continuity::GapTrace;
    using DlssNr::Continuity::TransitionTrace;
    LemmySdr::FrameReferences<Texture> refs;
    Texture input;
    latency219::Start policy;
    Window trace;
    TransitionTrace grid;
    GapTrace output;
    unsigned missing = 0, restored = 0, windows = 0, reopens = 0, switches = 0, grids = 0, toggles = 0;
    unsigned held = 0, drops = 0, invalid = 0;
    uint64_t skipped = 0, first = 1;
    bool enabled = true, fg = false;
    // Two hours of source periods at 120 Hz. Phase the events so missed calls never overlap gaps.
    for (uint64_t i = 1; i <= 864000; ++i)
    {
        const unsigned phase = i % 8640;
        const bool resize = phase == 200, resume = phase == 600;
        if (phase % 4320 == 1234)
        {
            fg = !fg;
            ++switches;
        }
        if (phase % 1728 == 1000)
        {
            enabled = !enabled;
            ++toggles;
        }
        if (resume || resize || !enabled)
        {
            policy.Gap();
            refs.Reset();
            reopens += resume;
        }
        policy.Frame(8500, 4200, 400, i == 1 ? 8334 : 8333, -1);
        assert(!policy.Early() && !policy.Held() && !policy.After());
        const bool cut = phase % 864 == 41;
        const bool miss = phase % 864 == 42;
        if (grid.Begin(enabled, resize, i))
            ++grids;
        if (enabled && !miss && grid.Result(i, skipped))
            assert(resize && skipped == 0);
        const auto event = output.Observe(i, !miss, skipped);
        if (event == GapTrace::Event::Missing) { ++missing; assert(miss && skipped == 1); }
        if (event == GapTrace::Event::Recovered) { ++restored; assert(!miss && skipped == 1); }
        if (cut || resume || resize || !enabled || miss)
        {
            refs.Invalidate();
            first = i + unsigned(!enabled || miss);
        }
        if (enabled && !miss)
        {
            refs.Rotate(input);
            input.stamp = i;
            unsigned age = i % 3;
            const auto* resolved = refs.Resolve(input, SourceFrame{i, i-age, age, true});
            if (i-age < first)
            {
                ++invalid;
                assert(!resolved);
            }
            else
                assert(resolved && *resolved == i-age);
            const LemmySdr::ScenePath p{ true, false, false, true, true, age!=0, 0, 1, 0 };
            float tone=.5f, colour=.5f;
            bool halo = true;
            p.CheckReference(tone, colour, halo);
            assert(halo == !age && tone == (age ? 0.f : .5f) && tone == colour);
        }
        if (trace.Add(Flags(true,cut,false,resize,resume,false,false,fg),
                      !enabled ? Result::Guides : miss ? Result::NoRecord : Result::Current, (i & 1) ? 299 : 300))
        {
            assert(trace.lowRoom == 32 && trace.count == 64);
            ++windows;
            trace.Clear();
        }
    }
    assert(windows == 13500 && !trace.count && invalid > 100);
    assert(missing == 1000 && restored == missing && grids == 50 && switches == 200 && reopens == 100 && toggles == 500);
    // Additional load on the very same controller at 30, 45 and 60 Hz. Repeated discontinuities and changes of rate.
    for (int cycle=0; cycle<300; ++cycle)
    {
        policy.Reset();
        for (int i=0; i<3600; ++i)
        {
            const int period = i<1200 ? 33333 : i<2400 ? 22222 : 16667;
            policy.Frame(11000,4000,800,period,policy.Held() ? policy.After() : -1);
            held += policy.Held();
            assert(policy.Early() >= 0 && policy.Early() <= 8500);
            if (i == 2100)
            {
                policy.Miss();
                ++drops;
                assert(!policy.Early() && !policy.After() && !policy.Held());
            }
        }
        assert(policy.Held());
    }
    assert(held && drops == 300);
    std::printf("PASS 864000 simulated 120 Hz periods, 500 NR toggles, 200 FG flag changes, 100 resizes, "
                "100 resumes, 1000 synthetic outages recovered, %u invalid references refused. "
                "1080000 further controller periods, %u holds, 300 misses.\n", invalid, held);
}
