# Görüntü, kare üretimi ve ölçülemeyen yollar

## Sade ve görüntü koruma

[Kurulum kılavuzundaki](../../../lemmylevni/OKU.md#L23) standart Small ve tek gerçek geçiş varsayılanı korunuyor. Paket kimliği, model dosyaları ve tercih yolları doğrulandı. Paket içinde bulunan ağırlık, bir denemenin o ağı kullandığını kanıtlamıyor.

[Yazılımsal Vulkan koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52566828330/job/162648227346) gerçek RenoDX aşamasını çalıştırdı. [Eşleme testinin](../../../tests/lab222/paired_rgba.py#L49-L105) önceki sürüm 9532cdcd ile d0cff786 arasındaki ilgili çekirdek, shader ve sınama girdilerinin aynı olduğunu Git ile kontrol etmesi, 2.1.21 referansına bağı kuruyor. Doğrudan yürütülen eski ağaçlar d0cff786, 61846f32 ve 780a7420. Yeni ağacın ürün dizinleri sabit 63312fbb ile aynı. Karşılaştırmada her şiddete 128 × 72 × 240 konum ayrıldı.

| Girdi | Sonuç | Sınır |
|---|---|---|
| Sade 1,00 / 2,00 / 3,00 | Her referansta 720 kare, geçmiş, çağrı, yeniden başlatma, ağ girişleri ve RGBA birebir. 2,00 için 2.211.840 konumda fark 0. | Deterministik ağ ikamesi. Gerçek Silver Optimized ve gerçek oyuna ait piksel yok. |
| Üç şiddetin ortak kayıt özeti | `bd07909d1c7170d2a4978d5623a8bf8ed66886a0a4dd47ee26e57e93f88f5e0f` | Tek başına 2,00 özeti değildir. |
| UI ve yapılandırma | Temiz tercih, standart Small / Silver, ACO eksikliği ve FP16 geri dönüşü için [320 düzen](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569108896/job/162656175731). Sayı yereli bozuksa [AYAR-01](YEREL.md) var. | RX 9070 XT seçimi, gerçek ACO oluşturma maliyeti ve sürücü önbelleği ölçülemedi. |

### Hızlı hareket ve sabit bindirmeler

[Windows WARP işi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570332371/job/162660434283) her sabit sürümün `GoruntuKoruma.h` kodunu kendi test programıyla derledi. [16 karelik girdi](../../../tests/lab222/kenar222.py) 320×192 RGBA8. Görüntü yatayda kare başına 37 birim kayıyor. Yapay NR yanıtına önceki kareden %10 eklendi. Ton, renk, HUD, zamansal işlem ve hale koruması açık, dither kapalı. İki sürümün 983.040 RGBA16F konumu **birebir aynı**, SHA-256 `f3f936ea8b589359f7595d0ac6cb48a49b400f67bdf80d5b4a68b28b7e80ace4`.

[176 bölge ve kare satırı](kenar.csv). Aşağıdaki sayılar 0–255 kod biriminde ortak çıktının yapay temiz kareden en büyük kanal farkları. Bunlar iki sürümün farkı veya yalnız filtre yüzünden oluşan kayıp değildir. Saç ve silah için geometrik desenler kullanıldı. X yönlü ortalama mutlak kenar değişimi ayrıntı göstergesi, kanal ortalamasının mutlak sapması renk göstergesi, komşu karelerin hata değişimi zamansal gösterge. İz, bulanıklık veya görünür titreme tanısı için tek başına yeterli değiller.

| Bölge | En büyük fark | En kötü kare, sıfır tabanlı | En büyük zamansal hata değişimi |
|---|---:|---:|---:|
| Koyu düz alan | 1,44 | 11 | 1,83 |
| Koyu doku | 1,19 | 12 | 1,59 |
| İnce çizgiler | 31,62 | 7 | 51,50 |
| Saç çizgileri | 22,97 | 2 | 40,38 |
| Silah kenarı | 15,93 | 14 | 23,95 |
| HUD | 22,00 | 4 | 39,63 |
| Nişangâh çevresi | 10,46 | 3 | 17,56 |
| Altyazı | 2,44 | 3 | 3,11 |
| Işık değişimi ve patlama alanı | 29,47 | 14 | 46,99 |
| Yeni görülen duvar | 10,625 | 9 | 13,95 |

Yeni görülen duvarda ilk iki karenin ortalama mutlak farkı 1,25057 ve 0,89596, tepe 10,625 ve 3,90137. Bir bölgenin ortalaması en kötü örneği gizleyebilir. En büyük mutlak X ayrıntı değişimi saç çizgilerinde 3,02, en büyük kanal ortalaması sapması nişangâh çevresinde 2,07. Ayrı [CPU karşılığıyla doğrulama](../../../arastirma/renk/warp_karsilastir.py) ton ve renk için ortalama 0,063, tepe 0,125, parlak kenar ve dokulu karanlık kontrolleri geçti. Yalnız HUD korumasında yazıda tepe 0,074, dışarıda 0,125. Dither denemesi −0,623 ile +0,500 arasındaydı.

## Boiling ve #503

[W3](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569108896/job/162656176171) asıl sıralama, her sürücüde HLSL ve DXBC için üçer temiz başlangıç, toplam 12. Her başlangıçta A–D 25'er kare, hata ve geçiş kipleri 12'şer kare. D3D12 debug katmanı ve GPU tabanlı doğrulama açık. Eski kaynak, gözden geçirilen kaynak ve dağıtılan ayrı işlem zincirinde eşleşmeyen karşılaştırma 0. Aşağıda aynı konumun yapay girişe göre değiştiği sayı veriliyor. Gönderim sayısı [sahte komut listesiyle](../../../tests/lab222/ghost_cost.py) alındı.

| Kip | #503 | Boiling | Dispatch | Sistem WARP | İmzalı WARP |
|---|---|---|---:|---:|---:|
| A | kapalı | kapalı | 0 | 0 | 0 |
| B | açık | kapalı | 1 | 15.994 | 15.994 |
| C | kapalı | 0,20 | 2 | 75.393 | 75.392 |
| D | açık | 0,20 | 3 | 85.679 | 85.678 |

**W3-01 · sürücü karşılaştırması, N dışında.** Sistem 10.0.26100.33648 ve Microsoft imzalı 1.0.23.0.20261130.1. [Ayrı karşılaştırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52571594983/job/162664848108) tam olarak aynı girdilerle tamamlanmış geri okumaları karşılaştırdı. A ve B'de değişen konum yok. C ve D'de yalnız kare 19, x=91, y=4, yeşil kanal. FP16 bit örüntüsü giriş ve imzalı sürücüde 0x367f, sistemde 0x367e, mutlak fark 0,000244140625. Bir FP16 basamağı. #503 kapalıyken de var. Her sürücü içinde eski ve güncel ürün eşleşiyor. Hangi aritmetik komutun fark yarattığı belirlenmedi. [Test kopyası](../../../tests/lab222/warp_piksel222.py) yalnız önceki karşılaştırmalar bittikten sonra okuma ekler.

[Önceki W3 tarihçesi](../W3.md) farklı sistem sürücüsünde gözlenen aralıklı hataları ve 1.0.23 kontrolünü belgeliyor. Birleşik E deneyi, ayrı yollar ve rota denemeleri ürün seçimi sayılmadı. [Rotalar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569108896/job/162656176341) 68 ayrı süreçle geçti. Özgün 2×2 ve 4×4 çalışmaları ürün değişikliğine dönüştürülmedi.

[ghost503_runtime](../../../tests/lemmylevni2/ghost503_runtime.py), [depth503](../../../tests/lemmylevni2/depth503.py), [boil_pass222](../../../tests/lemmylevni2/boil_pass222.py) ve [Slang sınaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569108896/job/162656175731) ile gerçek çalışma modeli ile istenen modeli ayıran koşullar, derinlik yönleri, güncel hareket, geçmiş, yanlış kaynak, geri dönüş ve kapanma sınandı. D3D12 sahnesi kontrollü girdiler kullanıyor. Gerçek oyundan alınmış derinlik veya etkin Silver Optimized ağ çıktısı değildi. Kullanıcı kartındaki etkinlik ölçülemedi.

## Platform, sunum ve oyun kapsamı

| İstenen yol | Gerçekte sınanan | Eksik veya geri çevrilen |
|---|---|---|
| CoD2 DX9 classic ve Ex | [Kurulu ZIP](DX9.md), WARP. Tam ekran istekleri, zorunlu pencereli yol, minimize ve dönüş, geçersiz Reset, ACK, yardımcı ve yüzey nesli | NR ve FG kapalı. Gerçek tam ekran, fiziksel Alt+Tab, ağ gecikmesi ve ekrana ulaşma ölçülmedi. |
| CoD2 iç çözünürlüğü ve Sade | [Önceki izde](../COD2.md) 2560×1440 → 2240×1344 → 2560×1440 için 136 ve 140 sonuçsuz çağrı. Denetimde `foveation210` oynatmasında 0/137 ve 0/141 eksik, 276 güncel eski ızgara, iki geçiş. | Eski izdeki 1.140 ve 1.047 ms, sunum kesintisine eşitlenmedi. 6,58–7,00 ms fark [ayrı benzetim](DX9.md). |
| WaW ve F5 | `cod220` 500 geçici, 500 düzen değişikliği, 32 reset bileşimi. Yerel duman çiftleri 100/100 tutuldu. Türkçe kurulum ve onarım ayrıca paket testinde. | Gerçek yaralanma, bulanıklık ve patlamada NR sürekliliği ölçülemedi. |
| Cronos | `cronos216` bir milyon kontrollü karar, 100 bin dönüş, biçim 10/26 ve bütçe denemeleri. `budget217` eski 74 aralık. | Oyun içi iz, ani P99 değişimi ve GPU süresi ölçülemedi. |
| DX11 ve DX12 | [Kurulu süreçler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52568168011), 20+20. INSERT, iki boyut değişimi, ikinci takas zinciri, çıkış ve INI özeti. [WARP kuyrukları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52569392375/job/162657186136) 16 geç kayıt reddi, 16 gerçek tamamlama, 4.096 bekleyen ve 4.096 hazır olay, kapanan tanıtıcılar. | D3D sürücü tamamlama tanısı sınırlı, fiziksel DRED yok. |
| Vulkan ve OpenGL | Lavapipe, eşzamanlama denetimi, başlık ve sürücü önbelleği, CPU köprüleri. [OpenGL pencereleri](OPENGL.md) x86 ve x64 ayrı. | x64 OpenGL 1.1 çöktü. OpenGL son görüntüde OpenFG desteklenmiyor. Fiziksel WSI ve GL 2+ yok. |
| Menü, dil ve durum | Bir temel tohumda 30.720 pasif çizim, beklenmeyen düzenleme 0. 1.344 eski API oturumu, 4.096 düzenleme, 64 oturumlar arası dönüş, 320 ek yeniden açma, 700 seçim, 7 sağlayıcı istisnası. TR/EN, klavye, odak geri verme ve bekleyen seçim. | Yerel ayar uyuşmazlığında [P2](YEREL.md). Sıradan pasif çizimde tetiklenmedi. 24 dilde görsel denetim yapılmadı. |
| Kişi, ten, pozlama, ton, hale | `skin222` 1.280 denetim. `person222` kapalı, dosya yok, boş ve okunamıyor, maske, 6.275 ağırlık. `nr_control220` RGB10 ve renk engelleri. `ffx_region222` HDR/sRGB ve sapma. Özgün ton ve renk işleri kaynak / gömülü shader ve WARP. | Gerçek kişi modeli, ten görüntüsü, fiziksel HDR ve tüm bilinmeyen biçimlerin görüntü kalitesi ölçülmedi. |
| OpenSR, FSR geri dönüşü, F5 | OpenSR başlangıcı ve altı bozuk PE, FSR sürücüsü ve SDK tercihi, tek yeniden deneme, pozlama, F5 kesme ve başarısız giriş kontrolleri | Harici yetkili NVIDIA dosyaları yok. Gerçek OpenSR ve OpenFG çalışması ölçülemedi. |
| OpenFG ve XeMFG | [İstek, sahte SDK, durum ve bekleme kayıtları](FG.md). 2×–6×, açık ve kapalı, dinamik koruma, yeniden etkinleşme. XeLL 100.000 sıralı kimlik, sayaç sarma ve ret. XeFG için 35.494 sanal sunum ve üç kuyruk kaydı, 28 kısalmış grup. | 4×–6× isteğe bağlı korumada P2. Gerçek üretilen, sunulan, görüntülenen, GPU'da tamamlanan kare sayıları veya ölçülmüş giriş gecikmesi yok. |

Bu tablo riskli ikilileri gösterir. Gerçek sağlayıcı ve modelin istendiği bütün çapraz bileşimler çalıştırılmadı. [80 yerel çağrı](cpu.tsv) içindeki 2.1.22 51 ve 2.1.21 29 komutundan 79'u geçti, Slang olmayan makinedeki `ghost_traffic` hatası Actions üzerinde aynı kaynakta giderildi. Bunlar iç içe aynı rutinleri kullanabildiğinden benzersiz test adedi olarak toplanamaz.

## Fiziksel ölçümün tekrar yolu

[Donanım ve ham şema](../../../tests/lab222/fps/README.md), [boş hücre](../../../tests/lab222/fps/empty.json), [süreç belleği](KAYNAK.md). Yalnızca izinli yerel çalıştırılabilir dosya ve ölçüm aracı kullanın. İlk hedef RX 9070 XT, Cronos, 1440p, Silver Optimized ve Sade 2,00. Eşleştirilen her iki çalışmada sahne, sürücü, çözünürlük, profil, gerçek etkin ayarlar ve FPS sınırı aynı olmalı. İlk model hazırlığı ile ısınma ayrıca tutulur. 1080p, 1440p ve desteklenen 4K, FG kapalı, XeFG ve varsa OpenFG ayrı hücrelerdir.

```bat
cd tests\lab222\fps
python -X utf8 -IB measure.py plan cell.json --pairs 5 > runs.json
python -X utf8 -IB measure.py run "D:\Test\OptiScaler.ini" B "D:\Test\Game.exe"
python -X utf8 -IB measure.py capture PresentMon-2.3.1-x64.exe 4120 newB-1.csv
python -X utf8 -IB measure.py trace newB-1.csv 4120 10000000 "XeFG 2x" --proof newB-1.json
python -X utf8 -IB measure.py analyze runs.json > report.json
```

PID, frekans ve sağlayıcı örnekleri gerçek kimlikleri gerektirir. Oyun başlatma ve kayıt işlemleri farklı kabuklarda yapılır. `cell.json` için boş şema ve `--proof` için doğrulanmış sağlayıcı ve GPU olayları gerekir. Laboratuvarın `old` kaydı d0cff78 ve `rev` kaydı 61846f32. Bu etiketler 2.1.21'i temsil etmiyor. En az beş dengeli 90 sn çifti, 89–91 sn denetimi ve eşlenmiş kaybın %95 üst sınırı korunuyor. Gerçek FPS kaybı %1, en yavaş %1 FPS kaybı %2, P99 artışı %2 sınırında. Ham aralıklarda P95, P99, P99,9, en kötü kare ve 33,3/50/100 ms üstü sayılar da gerekli. [Mevcut 14 test](../../../tests/lab222/fps/test_measure.py) geçti. Fiziksel uygun çift 0. Kazanç veya kabul sonucu yok.
