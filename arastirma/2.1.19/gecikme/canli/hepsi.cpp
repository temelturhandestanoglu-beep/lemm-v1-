#include "model.h"
int main(int argc, char** argv)
{
    const int frames = argc > 1 ? std::atoi(argv[1]) : 6000; const unsigned tohum = argc > 2 ? 0 : 3;
    std::printf("%-20s %-11s | gecikme  kapali bugun canli | FPS orani bugun canli | p99 fark | en uzun kapali bugun canli | dalga kapali bugun canli | saat farki | 5 ms+ gec: bugun canli (1000'de) | tut/birak\n", "", "");
    for (const Load& load : Loads) for (const Card& card : Cards)
    {
        Result a[3]; double worse[3] {}; double n = 0;
        for (unsigned s = 0; s < 3; ++s)
        {
            Result r[3] { run(load, card, 0, frames, 5 + s), run(load, card, 1, frames, 5 + s), run(load, card, 3, frames, 5 + s) };
            for (int m = 0; m < 3; ++m) { a[m].latency += r[m].latency / 3; a[m].fps += r[m].fps / 3; a[m].p99 += r[m].p99 / 3; a[m].longest = std::max(a[m].longest, r[m].longest); a[m].ripple += r[m].ripple / 3; a[m].uneven += r[m].uneven / 3; a[m].engaged += r[m].engaged; a[m].dropped += r[m].dropped; }
            for (size_t i = size_t(frames) / 6; i < size_t(frames); ++i) { ++n; const double o = r[0].iz[i].shown - r[0].iz[i - 1].shown; for (int m : { 1, 2 }) worse[m] += r[m].iz[i].shown - r[m].iz[i - 1].shown > o + 5; }
        }
        std::printf("%-20s %-11s | %6.1f %6.1f %6.1f | %.4f %.4f | %5.2f %5.2f | %5.1f %5.1f %5.1f | %5.2f %5.2f %5.2f %s | %5.2f %5.2f %5.2f | %5.2f %5.2f | %d/%d\n", load.name, card.name, a[0].latency, a[1].latency, a[2].latency,
            a[1].fps / a[0].fps, a[2].fps / a[0].fps, a[1].p99 - a[0].p99, a[2].p99 - a[0].p99, a[0].longest, a[1].longest, a[2].longest, a[0].ripple, a[1].ripple, a[2].ripple, a[2].ripple > a[0].ripple + .6 ? "!" : " ", a[0].uneven, a[1].uneven, a[2].uneven, 1000 * worse[1] / n, 1000 * worse[2] / n, a[2].engaged, a[2].dropped);
    }
}
