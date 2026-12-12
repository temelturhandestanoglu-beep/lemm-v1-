// GPL-3.0. Independent tests for the trip logic. No assumptions about GPU speed.
#include "../../OptiScaler/dlssnr/amd/MotionBudget.h"
#include "../../OptiScaler/dlssnr/amd/MotionWindow.h"
#include <cassert>
#include <cstdio>
using namespace LemmyMotion;

int main()
{
    Budget b;
    assert(b.Accept(0, 499, 1000000));
    assert(b.Accept(0, 500, 1000000));
    assert(!b.Accept(0, 500, 1000000));
    assert(!b.Accept(0, 1, 1000000));
    b = {};
    assert(b.Accept(10, 1009, 1000000));
    assert(b.Accept(10, 509, 1000000));
    assert(b.Accept(10, 1009, 1000000));
    assert(!b.Accept(10, 1010, 1000000));
    assert(!Budget().Accept(0, 1, 0));
    assert(!Budget().Accept(4, 4, 1000));
    assert(!Budget().Accept(4, 3, 1000));
    assert(Budget().Accept(UINT64_MAX - 10, UINT64_MAX, 1000000));
    Window win;
    Request req { 1, 0, 0, 1, &win, false };
    uint64_t seed = 212;
    bool had = false;
    Request old;
    for (unsigned i = 0; i < 5000000; ++i)
    {
        seed = seed * 6364136223846793005ULL + 1;
        const unsigned f = unsigned(seed >> 32);
        req.number += (f & 127) == 1 ? 2 : 1;
        req.ms += (f & 255) == 2 ? 150 : 33;
        req.menu = (f & 63) == 3;
        if ((f & 127) == 4)
            ++req.epoch;
        if ((f & 255) == 5)
            req.chain = req.chain == &win ? static_cast<void*>(&b) : static_cast<void*>(&win);
        if ((f & 15) == 6)
            req.generated = (f >> 10) % 6;
        const bool good = (req.epoch % 2 != 0) && !req.menu && req.generated >= 2 && req.generated <= 3;
        const bool expected = had && good && old.epoch == req.epoch && old.chain == req.chain &&
                              old.generated == req.generated && req.number == old.number + 1 && req.ms - old.ms < 100;
        assert(win.Advance(req) == expected);
        had = good;
        old = req;
    }
    std::puts("PASS H1 cost cutoff, invalid counters, sticky suspension and 5000000 mixed states");
}
