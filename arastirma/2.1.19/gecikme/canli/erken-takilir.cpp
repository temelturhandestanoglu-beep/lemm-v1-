#include "Latency219.h"
#include <cstdio>
// Kopru dongusu: kart her karede n us surer, oyunun kendi isi g us. Secenek denemeye basladiktan sonra sahne hafifler.
static void kos(const char* ad, bool duzelt, int64_t g, int64_t once, int64_t sonra)
{
    latency219::Start s; int64_t erken = 0, enc = 0; double top = 0; int say = 0, tut = 0; bool hafif = false; int gecis = -1;
    for (int i = 0; i < 40000; ++i)
    {
        if (!hafif && s.Early() >= 4000) { hafif = true; gecis = i; }
        const int64_t n = hafif ? sonra : once, period = std::max(n, g + erken);
        if (hafif && i > gecis + 2000) { top += period; ++say; enc = std::max(enc, erken); tut += s.Held(); }
        const int64_t bos = std::max<int64_t>(period - g - erken, 0); // oyunun cevabi bekledigi
        s.Frame(erken + bos + 6000, 6000, 900, period, s.Held() ? s.After() : -1);
        if (duzelt && !s.Held() && period < 12000 && s.Early()) s.Gap();
        erken = s.Held() ? 0 : s.Early();
    }
    std::printf("%-34s oyun %.1f ms, kart %.1f -> %.1f ms | gecisten 2000 kare sonra: tutma %d, erken bekleme %.1f ms, FPS %.1f (olmasi gereken %.1f)\n",
        ad, g/1e3, once/1e3, sonra/1e3, tut, enc/1e3, say ? 1e6*say/top : 0.0, 1e6/std::max(sonra, g));
}
int main(){
 struct { int64_t g,a,b; } y[] = {{2000,12500,9000},{5000,12500,9000},{7000,12500,9000},{7000,12500,11000},{4000,12500,8000}};
 for (auto& k : y) { kos("2.1.19", false, k.g, k.a, k.b); kos("deneme sifirlaninca", true, k.g, k.a, k.b); } }
