#include "model.h"
int main(int argc, char** argv)
{
    const int frames = 4000;
    for (int64_t room : { 0 }) for (int64_t tight : { 500 }) for (int lost : { 3 })
    {
        canli::Start::Room = room; canli::Start::Tight = tight; canli::Start::Lost = lost;
        double kazanc = 0, enkotuDalga = 0, enkotuFps = 1, enkotuP99 = 0, enkotuUzun = 0; int n = 0, bozuk = 0; std::string k1, k2, k3;
        for (const Load& load : Loads) for (const Card& card : Cards)
        {
            double g = 0, dalga = 0, fps = 0, p99 = 0, uzun = 0;
            for (unsigned s = 0; s < 3; ++s) { const Result a = run(load, card, 0, frames, 5 + s), b = run(load, card, 3, frames, 5 + s); g += (a.latency - b.latency) / 3; dalga += (b.ripple - a.ripple) / 3; fps += b.fps / a.fps / 3; p99 += (b.p99 - a.p99) / 3; uzun = std::max(uzun, b.longest - a.longest); }
            ++n; kazanc += g; const std::string ad = std::string(load.name) + "/" + card.name;
            if (dalga > enkotuDalga) enkotuDalga = dalga, k1 = ad; if (fps < enkotuFps) enkotuFps = fps, k2 = ad; if (uzun > enkotuUzun) enkotuUzun = uzun, k3 = ad; enkotuP99 = std::max(enkotuP99, p99);
            if (load.least && card.every == 0 && g < load.least) { ++bozuk; std::printf("   az kazanc: %s %.1f < %.0f\n", ad.c_str(), g, load.least); }
        }
        std::printf("yer %lld sikisik %lld birak %d: ort kazanc %.2f ms, en kotu dalga +%.2f (%s), FPS %.4f (%s), p99 +%.2f, en uzun +%.1f (%s), az kazanan %d\n", (long long)room, (long long)tight, lost, kazanc / n, enkotuDalga, k1.c_str(), enkotuFps, k2.c_str(), enkotuP99, enkotuUzun, k3.c_str(), bozuk);
    }
}
