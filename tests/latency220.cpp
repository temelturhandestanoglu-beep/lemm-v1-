// Exercise the actual x86 start policy, including a fall through the threshold while probing.
// No wall clock, FPS or input latency is measured by this test.
#include "../tools/dx9-x86/Latency219.h"
#include <cstdio>
using latency219::Start;

int main()
{
    int stuck = 0, trials = 0;
    long long frames = 0;
    for (int speed : { 4000, 5000, 8000, 10000, 11000 })
        for (int offset = 0; offset < 40; ++offset)
            for (int delay = 1; delay <= 30; ++delay)
            {
                Start s;
                const auto feed = [&](int us) {
                    s.Frame(9000, 4000, 800, us, s.Held() ? s.After() : -1);
                    ++frames;
                };
                for (int j = 0; j < Start::Window - 1 + delay; ++j)
                    feed(12000 + offset);
                if (s.Held() || s.Early() != std::min<int64_t>(Start::Step * delay, 4500))
                    return 2;
                // The first or second accelerated period brings the 32-sample mean below 12000 us.
                for (int j = 0; j < 180; ++j)
                    feed(speed);
                ++trials;
                if (s.Early() || s.Held() || s.After())
                    ++stuck;
                s.Gap();
                if (s.Early() || s.Held() || s.After())
                    return 3;
                for (int j = 0; j < 240; ++j)
                    feed(16667);
                if (!s.Held())
                    return 4;
                s.Reset();
                if (s.Early() || s.Held() || s.After())
                    return 5;
            }
    // A confirmed reset does not prescribe a new delay. LetGo detects a long gap
    // (including an Alt+Tab without input), while rapid changes keep actual periods.
    for (int64_t gap : { Start::Pause - 1, Start::Pause, Start::Pause + 1 })
    {
        Start s;
        for (int j = 0; j < 240; ++j)
            s.Frame(9000, 4000, 800, 16667, s.Held() ? s.After() : -1);
        if (!s.Held())
            return 6;
        for (int width : { 1024, 1920, 2560, 2560, 1024 })
        {
            if (gap >= Start::Pause)
                s.Gap();
            for (int j = 0; j < Start::Window - 1; ++j)
            {
                s.Frame(9000, 4000, 800, width == 2560 ? 18000 : 16667, s.Held() ? s.After() : -1);
                if (gap >= Start::Pause && (s.Held() || s.Early()))
                    return 7;
                if (gap < Start::Pause && !s.Held())
                    return 8;
            }
        }
        s.Miss();
        const int remaining = s.Remaining();
        for (int j = 0; j < 3; ++j)
            s.Gap();
        if (!remaining || s.Remaining() != remaining)
            return 9;
    }
    std::printf("latency220: stuck=%d/%d, simulated frames=%lld\n", stuck, trials, frames);
    return stuck != 0;
}
