// boyut.cpp : cozunurluk degisimi. Ayni aygitta sahne (nr::renodx::Stage) yok edilip baska boyda yeniden kurulur, her acilista yontem, guc ve stil rastgele surer.
// Ayni (boy, tohum) cifti her gelisinde, oncesinde ne kosmus olursa olsun, ayni goruntuyu ve ayni ag girdisini vermeli; bellek ilk turdan sonra buyumemeli.
#include <cstdio>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <map>
#include <random>
#include <string>
#include <vector>
void* g_gpu;
#define BOY(w) int ana_##w(int, char**)
BOY(426); BOY(640); BOY(704); BOY(853); BOY(1280); BOY(1472);
static uint64_t dosya(const std::string& p) { std::ifstream f(p, std::ios::binary); std::vector<char> b((std::istreambuf_iterator<char>(f)), {}); uint64_t h = 1469598103934665603ull; for (unsigned char c : b) { h ^= c; h *= 1099511628211ull; } return b.empty() ? 0 : h; }
static long rss() { long a = 0, r = 0; std::ifstream s("/proc/self/statm"); s >> a >> r; return r * 4 / 1024; }
int main(int argc, char** argv)
{
    // boyut NET SPV TUR GECICI RESIM RW RH
    struct Boy { const char* ad; int (*ana)(int, char**); }; const Boy B[] = {{"426x240", ana_426}, {"640x360", ana_640}, {"704x400", ana_704}, {"853x480", ana_853}, {"1280x720", ana_1280}, {"1472x480", ana_1472}};
    std::mt19937 g(24124); std::map<std::pair<int, int>, std::pair<uint64_t, uint64_t>> ilk; int onceki = -1, ayni = 0, yeni = 0; const int tur = std::atoi(argv[3]); std::string t = argv[4], r1 = t + "/boyut.rgb", r2 = t + "/boyut.oz";
    for (int i = 0; i < tur; ++i)
    {
        int b; do b = int(g() % 6); while (b == onceki); onceki = b; const int tohum = 1 + int(g() % 3); std::string s = std::to_string(tohum * 31), k = std::to_string(5 + 4 * tohum);
        std::vector<std::string> a = {"karma", argv[1], argv[2], s, "00", k, tohum % 2 ? "1" : "0", r1, r2, argv[5], argv[6], argv[7]}; std::vector<char*> p; for (auto& x : a) p.push_back(x.data());
        if (B[b].ana(int(p.size()), p.data())) { std::printf("HATA %s tur %d\n", B[b].ad, i); return 1; }
        const auto o = std::make_pair(dosya(r1), dosya(r2)); auto [it, taze] = ilk.emplace(std::make_pair(b, tohum), o); if (taze) ++yeni; else if (it->second != o) { std::printf("FARKLI %s tohum %d tur %d\n", B[b].ad, tohum, i); return 1; } else ++ayni;
        if (i % 10 == 9) { std::printf("acilis %d: bellek %ld MB, yinelenen %d / hepsi ayni, ilk kez %d\n", i + 1, rss(), ayni, yeni); std::fflush(stdout); }
    }
    std::printf("TAMAM %d acilis, %d cift yinelendi ve ayni cikti, %d ilk\n", tur, ayni, yeni); return 0;
}
