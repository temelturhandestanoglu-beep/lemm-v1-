#include "../OptiScaler/menu/LemmylevniTranslation.h"
#include <cassert>
#include <iostream>
#include <string>

int main()
{
    using Lemmylevni::Locale::TranslateDisplay;
    auto translated = TranslateDisplay("mochizuki 1920x1080 (model 960x540, 2 passes) (dynamic resolution, frame 1600x900), network 2.10 ms (p95 2.90), 40 frames");
    assert(translated == "Mochizuki 1920x1080 (model 960x540, 2 geçiş) (dinamik çözünürlük, kare 1600x900), ağ 2.10 ms (p95 2.90), 40 kare");
    assert(TranslateDisplay("mochizuki 1920x1080, network 2.10 ms (p95 2.90), 40 frames") ==
           "Mochizuki 1920x1080, ağ 2.10 ms (p95 2.90), 40 kare");
    assert(TranslateDisplay("mochizuki: MochizukiNrRuntime.dll did not load (error 193)") ==
           "Mochizuki: MochizukiNrRuntime.dll yüklenemedi (hata 193)");
    assert(TranslateDisplay("network build failed at 1920x1080: insufficient VRAM for 1920x1080 (need 4000 MB, free 1000 MB of a 12000 MB budget)") ==
           "1920x1080 boyutunda ağ oluşturulamadı: 1920x1080 için VRAM yetersiz (gereken 4000 MB, boş 1000 MB, bütçe 12000 MB)");
    assert(TranslateDisplay("NR without upscaling (FidelityFX): mochizuki: session ready") ==
           "Yükselticisiz NR (FidelityFX): Mochizuki: oturum hazır");
    assert(TranslateDisplay("mochizuki: session ready") == "Mochizuki: oturum hazır");
    assert(TranslateDisplay("RX 7000 ağı kapalı: network build failed at 1920x1080: an unknown exception") ==
           "RX 7000 ağı kapalı: 1920x1080 boyutunda ağ oluşturulamadı: bilinmeyen istisna");
    assert(TranslateDisplay("DRIVER_CODE_0x1234") == "DRIVER_CODE_0x1234");
    assert(TranslateDisplay("C:\\Türkçe [Oyunlar]\\models\\running.bin") == "C:\\Türkçe [Oyunlar]\\models\\running.bin");
    assert(TranslateDisplay("Mochizuki: oturum hazır") == "Mochizuki: oturum hazır");
    // Wildcard templates never reinterpret a filename or manufacture a measured value.
    assert(TranslateDisplay("mochizuki: a.dll did not load (error nope)") == "mochizuki: a.dll did not load (error nope)");
    assert(TranslateDisplay("x: y") == "x: y");
    const std::string tooLong(5000, 'x');
    assert(TranslateDisplay(tooLong) == tooLong);
    for (int n=0;n<100;++n) {
        const auto text = "mochizuki: " + std::string(n,'(') + " (NO NR)";
        const auto output=TranslateDisplay(text);
        assert(output.size() < text.size() + 200);
    }
    std::cout << "Türkçe dinamik durum: iç içe 4 tür, sayısal doğrulama, dosya adı, ölçüm korunumu ve bütçe sınırları geçti\n";
}
