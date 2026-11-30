# C4 — kabul edilen renk sadakati

Durum: **TAMAM**. Talimattaki C4 algoritması ve bağlantıları aynen uygulandı. `NrChromaFidelity=0` varsayılanı korur; yeni ayar yalnız mevcut SDR NR Colour Guard yolunda etkilidir. Yeni HostProgress/GuideProgress sarmalayıcısı eklenmedi. Mevcut taşıma yolu uygunluk koşulları değiştirilmedi.

## RED ve iki kabul koşusu

Taban gerçek HLSL yeni kromatiklik beklentisinde başarısız oldu; helper API yokluğu ayrıca derleme RED verdi. Config alanı yoktu; DX12'nin gerçek sabit yapısı 32 bayt/8 değerdi ve 13 kontrol başarısız oldu. Taban f=0 readback'i 524288 bayt, SHA-256 `76c57dcd17cd341af4d84a5c5e47962e82c77f3d9bb4836df524938e143b799c`.

İlk tam kabul koşusu, tabandaki `nr_colour_guard_tests.cpp:63` eski `nr::fast::FramePlan` adında derlenemedi. Üretimdeki değişmemiş API `nr::lemmy_fast::FramePlan` olduğu için testin yalnız bu adı düzeltildi; algoritma veya beklenti değiştirilmedi. İlk başarısız kayıt silinmedi.

İkinci tam koşu başarılı: dört gerçek CPU test programı, üç DXIL kaynak kapanışı ve üç SPIR-V aşaması, gerçek derlenmiş HLSL üzerinde yazılımsal Vulkan kontrolleri. 31 runner kontrol grubu; C4 özel shader bölümünde 7 vaka/11 kare; bütün eski/yeni shader senaryoları korunuyor. Yapılandırma ve DX12 üretim ifadelerinde 31/31 vaka başarılı. Bunlar bütün DX12 sürücüsünün çalıştırıldığı anlamına gelmez.

`--baseline-chroma-zero` argümanı verilerek eski/yeni f=0 çıktıları bayt bayt karşılaştırıldı: aynı 524288 bayt ve aynı SHA-256. C4 shader en yüksek parlaklık hatası `6.21476e-08`, kromatiklik hatası `2.85848e-07`, orta nokta hatası `9.31109e-08`; talimat eşiklerinin altında.

## Gömülü shader farkı

Sabit DXC ile Tiles, Reduce ve Apply başlıkları yeniden üretildi. Tiles/Reduce yürütülebilir LLVM gövdeleri ve intrinsic deklarasyonları birebir aynı. Tam disassembly'deki dört değişik satır: shader hash, cbuffer 32→36 boyutu, Parameters tipine dokuzuncu float ve kaynak metadatasındaki boyut. Reduce'daki dört ek bayt bu DXIL metadata kodlamasına aittir; ek shader komutu yoktur. Ayrıntılı fark ve parça hashleri `shader-diff/` altındadır.

## Sınırlar

Windows, fiziksel GPU ve oyun çalıştırılmadı. Yazılımsal Vulkan koşusu fiziksel GPU/oyun performansı kanıtı değildir. Testler kabul sırasında commit öncesi çalışma ağacında yürütüldü; JSON'daki source_sha256 alanları test edilen gerçek dosyaları bağlar. D aşamasında son temiz commit üzerinde yeniden çalıştırılacaktır.
