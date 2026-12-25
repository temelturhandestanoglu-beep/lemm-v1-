#include "model.h"
int main(int argc, char** argv)
{
    const int frames = std::atoi(argv[1]); const int seeds = std::atoi(argv[2]);
    for (int m : { 1, 3 })
    {
        double fps = 1, p99 = 0, dalga = 0, kazanc = 0, bes = 0; std::string a1, a2, a3, a4; int n = 0;
        for (const Load& load : Loads) for (const Card& card : Cards)
        {
            double f = 0, p = 0, d = 0, g = 0, w = 0, tot = 0;
            for (int s = 0; s < seeds; ++s) { const Result a = run(load, card, 0, frames, 50u + s), b = run(load, card, m, frames, 50u + s); f += b.fps / a.fps / seeds; p += (b.p99 - a.p99) / seeds; d += (b.ripple - a.ripple) / seeds; g += (a.latency - b.latency) / seeds;
                for (int i = frames / 6; i < frames; ++i) { ++tot; w += b.iz[i].shown - b.iz[i - 1].shown > a.iz[i].shown - a.iz[i - 1].shown + 5; } }
            w = 1000 * w / tot; ++n; kazanc += g; const std::string ad = std::string(load.name) + "/" + card.name; const bool uygun = card.every >= 0;
            if (uygun && f < fps) fps = f, a1 = ad; if (uygun && p > p99) p99 = p, a2 = ad; if (uygun && d > dalga) dalga = d, a3 = ad; if (uygun && w > bes) bes = w, a4 = ad;
        }
        std::printf("%s: ort kazanc %.2f | FPS en az %.4f (%s) | p99 +%.2f (%s) | dalga +%.2f (%s) | 5 ms+ gec 1000'de %.2f (%s)\n", m == 1 ? "bugun" : "canli", kazanc / n, fps, a1.c_str(), p99, a2.c_str(), dalga, a3.c_str(), bes, a4.c_str());
    }
}
