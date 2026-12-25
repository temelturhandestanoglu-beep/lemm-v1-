#include "model.h"
int main(int argc, char** argv)
{
    const int l = std::atoi(argv[1]), c = std::atoi(argv[2]); const int frames = 900; const unsigned s = 5;
    const Load& load = Loads[l]; const Result a = run(load, Cards[c], 0, frames, s), b = run(load, Cards[c], 3, frames, s);
    std::printf("%s / %s: kapali fps %.2f canli %.2f, tut %d birak %d\n", load.name, Cards[c].name, a.fps, b.fps, b.engaged, b.dropped);
    int once = -1; for (int i = 60; i < frames; ++i) if (b.iz[i].after >= 0 && b.iz[i - 1].after < 0) { once = i; break; }
    if (once < 0) return 0;
    std::printf("  kare  basla-vurus  bekledi  hazir  vurus araligi | G' | gosterim araligi (kapali)\n");
    for (int i = once - 6; i < once + 14; ++i) { const auto& z = b.iz[i]; const auto& o = b.iz[i - 1];
        std::printf("%5d %s %8.2f %8.2f %7.2f %7.2f | %6.2f | %6.2f (%6.2f)\n", i, z.after >= 0 ? "T" : " ", z.begin - o.freed, z.waited, z.behind, z.freed - o.freed, z.freed - z.behind - z.begin - z.waited, z.shown - o.shown, a.iz[i].shown - a.iz[i - 1].shown); }
}
