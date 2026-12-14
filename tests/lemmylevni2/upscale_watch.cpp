#include <menu/UpscaleWatch.h>
#include <cassert>
#include <cstdio>

int main()
{
    using namespace LemmySR;
    Watch w;
    // EXODUS: initialization is not proof of SR. Switching on final-image NR is not a recovery.
    assert(w.Update(0, true, false) == Event::Quiet);
    assert(w.Update(29999, true, false) == Event::Quiet);
    assert(w.Update(30000, true, false) == Event::Missing);
    assert(w.Update(55500, true, false) == Event::Quiet && w.missing);
    assert(w.Update(72000, true, false) == Event::Quiet && w.missing);
    assert(w.Update(72005, true, true) == Event::Recovered && !w.missing);
    assert(w.Update(72015, true, true) == Event::Quiet);
    // Crossing a menu or loading screen briefly should not produce another warning.
    assert(w.Update(73000, true, false) == Event::Quiet);
    assert(w.Update(81000, true, true) == Event::Quiet);
    assert(w.Update(111000, true, false) == Event::Quiet);
    assert(w.Update(141000, true, false) == Event::Missing);
    // WaW and other bridges do not need native DX12 upscale inputs.
    assert(w.Update(142000, false, false) == Event::Quiet && !w.missing);
    assert(w.Update(542000, false, false) == Event::Quiet && !w.missing);
    assert(w.Update(542100, true, false) == Event::Quiet);
    assert(w.Update(1, true, false) == Event::Quiet);
    assert(w.Update(30001, true, false) == Event::Missing);
    assert(!ngxSrRequested.load() && !ffxSrRequested.load());
    ffxSrRequested.store(true);
    assert(!ngxSrRequested.load() && !fsr2Requested.load() && !fsr3Requested.load());
    assert(!fsr2Requested.exchange(true));
    assert(fsr2Requested.exchange(true) && !fsr3Requested.load());
    assert(!fsr3Requested.exchange(true) && !ngxSrRequested.load());
    std::puts("PASS SR missing, recovered, late, reset, interop, independent request flags");
}
