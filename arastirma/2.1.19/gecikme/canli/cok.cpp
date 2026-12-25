#include "ic.h"
int main(int argc, char** argv)
{   // cok tohum: FPS orani, dalga, en uzun; agir cizimli yukler
    const int n = std::atoi(argv[1]), seeds = std::atoi(argv[2]);
    for (int l = 9; l < int(std::size(Loads)); ++l) for (int c = 0; c < 5; ++c)
    {
        double f = 0, f2 = 0, d = 0, p = 0, u = 0, g = 0, uz = 0, kapUz = 0;
        for (int s = 0; s < seeds; ++s) { const Result a = run(Loads[l], Cards[c], Off, n, 100u + s), b = run(Loads[l], Cards[c], Beat, n, 100u + s); const double r = b.fps / a.fps - 1; f += r / seeds; f2 += r * r / seeds; d += (b.ripple - a.ripple) / seeds; p += (b.p99 - a.p99) / seeds; u += (b.uneven - a.uneven) / seeds; g += (a.latency - b.latency) / seeds; uz += b.longest / seeds; kapUz += a.longest / seeds; }
        std::printf("%-18s %-17s FPS %+.3f%% (+-%.3f)  dalga %+.2f  p99 %+.2f  uneven %+.2f  en uzun ort %.1f -> %.1f  kazanc %.1f\n", Loads[l].name, Cards[c].name, 100 * f, 100 * std::sqrt(std::max(0., f2 - f * f) / seeds), d, p, u, kapUz, uz, g);
    }
}
