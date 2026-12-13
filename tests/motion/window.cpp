#include "../../OptiScaler/dlssnr/amd/MotionWindow.h"
#include <cassert>
#include <cstdio>
using namespace LemmyMotion;

int main()
{
    int count = 0;
    for (int mask = 0; mask < 32; ++mask)
        for (unsigned n = 0; n <= 8; ++n)
            for (int wanted = -1; wanted <= 8; ++wanted)
            {
                const bool ok = Eligible(mask & 1, mask & 2, mask & 4, mask & 8, mask & 16, n, wanted);
                assert(ok == (mask == 15 && (wanted == 2 || wanted == 3) && wanted == int(n)));
                const bool edge = Eligible(mask & 1, mask & 2, mask & 4, mask & 8, mask & 16, n, wanted, true);
                assert(edge == (mask == 15 && wanted >= 1 && wanted <= 5 && wanted == int(n)));
                ++count;
            }
    Window guard;
    Request r { 1, 0, 0, 1, &guard, false };
    for (unsigned i = 0; i < 30 * 3600; ++i)
    {
        r.ms = i * 1000u / 30;
        ++r.number;
        assert(!guard.Advance(r));
    }
    for (unsigned i = 0; i < 10000; ++i)
    {
        auto step = [&](unsigned n, unsigned dt = 33) {
            r.ms += dt;
            ++r.number;
            r.generated = n;
            return guard.Advance(r);
        };
        assert(!step(2) && step(2) && !step(3) && step(3));
        ++r.number;
        assert(!step(3) && step(3));
        r.menu = true;
        assert(!step(3));
        r.menu = false;
        assert(!step(3) && step(3));
        assert(!step(3, 100) && step(3, 99));
        r.epoch += 2;
        assert(!step(3) && step(3));
        r.chain = r.chain == &guard ? static_cast<void*>(&count) : static_cast<void*>(&guard);
        assert(!step(3) && step(3));
        guard.Clear();
        assert(!step(3) && step(3) && !step(1));
    }
    r.edge = true;
    for (unsigned n = 1; n <= 5; ++n)
    {
        guard.Clear();
        r.generated = n;
        assert(!guard.Advance(r));
        ++r.number;
        assert(guard.Advance(r));
        r.menu = true;
        assert(!guard.Advance(r));
        r.menu = false;
    }
    std::printf("PASS %d combinations, 108000 2x frames, 10000 transitions\n", count);
}
