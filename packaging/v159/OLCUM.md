# 1.5.8 ve 1.5.9 ölçümleri

## ANR B16 görüntüsü

Gerçek ANR FG-V.B16 Linux kiti, Mesa 25.0.7 llvmpipe, 1920 × 1080 ve portable yol kullanıldı. Görüntüler A2B10G10R10 biçiminde okundu. Aşağıdaki hatalar RGB kanallarının 0–255 ölçeğinde ortalama mutlak farkıdır.

Aynı 2016 × 1128 hareket dokusunun etkin 1920 × 1080 bölgesi (96, 48) noktasında başlıyor. SL1/D3D12, SL2/D3D12 ve SL2/Vulkan etiketleri derlenen üretim koduyla tekrar oynatıldı. Üçünün de seçtiği bölge eski kodda (0, 0), yeni kodda (96, 48) idi. Her birinin seçtiği bölgeyi modelin tam ekran test girişine kopyaladık. Renk, derinlik ve program iki çalıştırmada aynıydı. Windows oyununda çekim yapılmadı.

| 24 px hareket, 2× | 1.5.8 | 1.5.9 |
|---|---:|---:|
| Üç piksel genişliğindeki çizginin eski ve sonraki konumunda kalan iz | 62,03 | 6,32 |
| Çizginin ara karede kaplaması gereken pikseller | 186,56 | 65,86 |
| Yeni görünen arka plan | 31,43 | 2,91 |
| Hareketli alan | 9,45 | 1,55 |
| Üreticinin ayrı sahnesinde referansa göre tam kare PSNR | 38,50 dB | 79,77 dB |

Ters yönde 36 px / 3× deneyinde ortalama hareketli alan hatası 10,72’den 1,61’e, 4× deneyinde 11,16’dan 1,94’e indi. Durağan sahnede her iki sürümde de 0,1524 çıktı. Kitin çıktısı birden fazla ara karede çarpanın son fazıdır. Karşılaştırma için kitin raporladığı gerçek faz kullanıldı.

Ayrı bir deneyde 24 px / 2× hareket üzerinde opak nişangâh gömülü olduğunda hata 39,27, HUD’suz sahne üretildikten sonra ayrı shader ile çizildiğinde 0,06 çıktı. Bu iki HUD tekniğinin karşılaştırmasıdır. Altı sahne/faz çiftinde iki alfa biçimi denendi. HUD dışındaki RGB pikselleri çizim işleminde birebir korundu.

Üreticinin üç doğal çözünürlük ve iki fazdaki altı referansından beşi manifestteki BF16 eşiğini geçti. 1440p / 4× taşınabilir çekirdek 82,901 dB elde etti, eşik 82,988 dB idi. Tekrar çalıştırma aynı farkı verdi. Bu üretici modelinin yazılım sürücüsündeki sonucudur.

## Sunum ve XeMFG

İki sürümün üretim sunum kodu gerçek Linux monotonik saati ve çekirdek zamanlayıcılarıyla çalıştırıldı. Her hücre ve sürüm için 64 çağrı yapıldı.

| Beklemeye izin vermeyen çağrı | 1.5.8 medyan | 1.5.9 medyan |
|---|---:|---:|
| 15 temel FPS / 2× | 33,39 ms | <0,001 ms |
| 30 temel FPS / 4× | 8,47 ms | <0,001 ms |
| 60 temel FPS / 4× | 4,16 ms | <0,001 ms |

Normal bloklayan 30 FPS / 4× kontrolü 12 eşlenmiş turda tekrarlandı. 1.5.9 altı turda daha hızlı, altı turda daha yavaştı. Tur p95’lerinin medyanı 9,529 ms ve 9,674 ms idi. Bu kontrolde tekrarlanabilir bir kazanç görülmedi.

XeMFG’de 64 bölge senaryosunda kaybedilen geçerli alan sayısı 14’ten 0’a, Intel’e verilen uyumsuz alan sayısı 10’dan 0’a indi. Paketli Intel DLL’sinin iki hareket ölçeği ekseninden biri sıfır olduğunda hata dalına girdiği doğrulandı. Bu durumda diğer sağlayıcılarda geçerli ölçek değiştirilmeden, sadece XeMFG’de ilgili karede üretim atlanıyor.

Yeni sürümün XeMFG görüntüsü ve fiziksel girişten ekrana gecikmesi ölçülmedi. Önceki gerçek Windows yazılım adaptörü testinde aynı Intel DLL’si UNSUPPORTED_DEVICE sonucuyla bağlam oluşturmayı reddetti.

## Tekrar üretme

Kaynak arşivindeki `tests/anr_atlas_replay159.py --help` gerçek üretici referansının A/B karşılaştırmasını çalıştırır. Aynı komuta `--scene thin` eklemek tablodaki üç piksellik çizgiyi ve iz bölgesini tekrar üretir. `tests/fg_spacing_wallclock159.py --help` sürüm başına sunum ölçümünü çalıştırır. Yeni SDK ve yaşam süresi regresyonları `packaging/v155/run-tests.py --version 1.5.9` grubundadır.
