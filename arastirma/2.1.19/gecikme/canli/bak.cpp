#include "ic.h"
int main(int argc, char** argv)
{   // yuk kart tohum: sinama ve tutma donemleri, sonda ne kadar geride
    const Load& L = Loads[std::atoi(argv[1])]; const Card& C = Cards[std::atoi(argv[2])]; const unsigned s = unsigned(std::atoi(argv[3])); const int n = argc > 4 ? std::atoi(argv[4]) : 2400;
    const Result a = run(L, C, Off, n, s), b = run(L, C, Beat, n, s);
    std::printf("%s / %s: fps %.2f -> %.2f\n", L.name, C.name, a.fps, b.fps);
    int kip = 0, bas = 0; for (int i = 1; i <= n; ++i) { const int y = i == n ? -1 : b.kare[i].by >= 0 ? 2 : b.kare[i].early ? 1 : 0; if (y != kip) { double q = 0; for (int j = bas; j < i; ++j) q += b.kare[j].behind + b.kare[j].waited; const double fark = b.kare[i - 1].generated - a.kare[i - 1].generated;
        std::printf("  %4d-%4d %-6s kuyruk %5.1f ms, sonunda %6.1f ms geride\n", bas, i - 1, kip == 2 ? "tutma" : kip ? "sinama" : "kendi", q / (i - bas), fark); kip = y; bas = i; } }
}
