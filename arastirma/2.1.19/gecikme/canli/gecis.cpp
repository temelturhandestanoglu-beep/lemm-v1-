#include "model.h"
// Yukleme ekrani, kopan vurus, ani hafifleme/agirlasma: gosterilen araliklar, kapali ile yan yana
static void yaz(const char* ad, const Load& load, const Card& card, Script s, int once)
{
    for (int m : { 1, 3 }) { const Result a = run(load, card, 0, 1500, 5, s), b = run(load, card, m, 1500, 5, s); double gec = 0; int kac = 0; std::string sat;
        for (int i = once - 2; i < 1490; ++i) { const double o = a.iz[i].shown - a.iz[i - 1].shown, y = b.iz[i].shown - b.iz[i - 1].shown; if (y > o + 1.5) ++kac, gec += y - o; if (i < once + 12) { char t[32]; std::snprintf(t, 32, " %.0f/%.0f", y, o); sat += t; } }
        std::printf("%-34s %-6s gec %2d kare, %5.1f ms |%s\n", ad, m == 1 ? "bugun" : "canli", kac, gec, sat.c_str()); }
}
int main()
{
    Load l = { "tek", 16.5, 2.4, 2.5, .9, .3, .6, .8, 0, .05 }; const Card& c = Cards[1];
    yaz("33>16 ms, 600 ms duraklama", l, c, { [](int i, double n) { return i < 1000 ? n + 16 : n; }, [](int i) { return i == 1001 ? 600. : 0.; } }, 1001);
    yaz("33>16 ms, kesintisiz", l, c, { [](int i, double n) { return i < 1000 ? n + 16 : n; } }, 1000);
    yaz("33>25 ms, kesintisiz", l, c, { [](int i, double n) { return i < 1000 ? n + 16 : n + 8; } }, 1000);
    yaz("16>33 ms, kesintisiz", l, c, { [](int i, double n) { return i < 1000 ? n : n + 16; } }, 1000);
    yaz("16>33 ms, 600 ms duraklama", l, c, { [](int i, double n) { return i < 1000 ? n : n + 16; }, [](int i) { return i == 1001 ? 600. : 0.; } }, 1001);
    yaz("33>16 ms, bir vurus kayip", l, c, { [](int i, double n) { return i < 1000 ? n + 16 : n; }, nullptr, [](int i) { return i == 1000; } }, 1000);
    yaz("33>16 ms, 60 vurus kayip", l, c, { [](int i, double n) { return i < 1030 ? n + 16 : n; }, nullptr, [](int i) { return i >= 1000 && i < 1060; } }, 1030);
    yaz("sabit 33", l, c, { [](int, double n) { return n + 16; } }, 1000);
    yaz("sabit 16", l, c, {}, 1000);
    yaz("tek 40 ms'lik oyun takilmasi", l, c, { nullptr, [](int i) { return i == 1001 ? 40. : 0.; } }, 1001);
    yaz("tek 12 ms'lik NR takilmasi", l, c, { [](int i, double n) { return i == 1001 ? n + 12 : n; } }, 1001);
    Load h = l; h.drawing = 8; h.nr = 26; h.game = 12; h.copy = h.upload = 2; h.generation = 3.3;
    yaz("4K agir: tek 8 ms NR takilmasi", h, c, { [](int i, double n) { return i == 1001 ? n + 8 : n; } }, 1001);
}
