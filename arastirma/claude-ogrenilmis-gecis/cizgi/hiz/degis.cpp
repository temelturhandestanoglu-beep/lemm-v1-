// Ayni surecte, ayni aygitta cozunurluk degisimi: 640x360 -> 1024x576 -> 640x360 -> 1024x576
#include <cstdio>
#include <string>
void* g_gpu = nullptr;
int kos_kucuk(int, char**); int kos_buyuk(int, char**);
int main(int argc, char** argv) {   // degis NET SPV GUC DERINLIK KLASOR RESIM RW RH
    std::string f = argv[5]; int tur = 0;
    for (auto kos : { kos_kucuk, kos_buyuk, kos_kucuk, kos_buyuk }) {
        std::string rgb = f + "/d" + std::to_string(tur) + ".rgb", oz = f + "/d" + std::to_string(tur) + ".oz"; ++tur; char S[] = "S", K[] = "40";
        char* a[] = { argv[0], argv[1], argv[2], S, argv[3], K, argv[4], rgb.data(), oz.data(), argv[6], argv[7], argv[8] }; if (kos(12, a)) return 1; }
    return 0; }
