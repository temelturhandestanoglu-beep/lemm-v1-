#include "../../OptiScaler/dlssnr/amd/MotionWindow.h"
#include <cassert>
#include <cstdio>

using namespace LemmyMotion;

int main()
{
    assert(Options(0) == 0);
    assert(Options(1) == Camera);
    for (unsigned bits = 0; bits < 32; bits += 2)
    {
        uint64_t epoch = NextSession(0, bits);
        assert(Options(epoch) == bits);
        assert(bool(epoch & 1) == (bits != 0));
        assert(Options(NextSession(epoch, 0)) == 0);
        assert(Options(epoch + 1) == 0 || bits == 0);
        assert(NextSession(epoch, bits) > epoch);
        Window window;
        Request r { 1, 1, 16, epoch, &window, false, true };
        assert(!window.Advance(r));
        ++r.number;
        assert(window.Advance(r) == bool(bits));
        ++r.number;
        r.epoch = NextSession(epoch, bits);
        assert(!window.Advance(r));
    }
    std::puts("PASS default off, legacy mode, independent flags, warm-up and GPU suspension");
}
