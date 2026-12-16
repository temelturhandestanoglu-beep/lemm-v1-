# Lemmylevni 2.1.12 · Sürüm doğrulaması

17 Aralık 2026 · [Sürüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.12) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49911313251) · [Yayın ve indirme denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49920130555)

**Kapsam**  
Sonuçlar 2.1.11 ile karşılaştırmalı işlemci testlerine, sahte sürücüye ve Windows’un yazılımsal grafik işlemcisi WARP’a dayanır. Oyun oturumlarından alınan [15 rapor](../README.md) önceki sürümlere aittir. RX 9070 XT’de bu sürümün performansı ölçülmedi. ASD ve oyun motorunun shader hazırlığı kapsam dışıdır.

## NR hangi durumda toparlanıyor?

| Durum | 2.1.12 davranışı | Kontrol |
|---|---|---|
| 60 → 30 → 60 FPS | Süreklilik koruması geçişe girerken son 32 geçerli aralık tutarlıysa yeni ritmi kullanır. 30 FPS taban ve 2× FG için kaynak hız hâlâ 30 FPS’dir. | Ani düşüş, GPU süresi ve hazır olmayan ağ engelleri korundu. |
| NR etkin, sonuç yok | En az 250 ms’ye yayılan en az dört ardışık başarısız denemeden sonra bir sonraki uygun çağrıda geçmiş bir kez temizlenebilir. | Beklenen hazırlık, kapatma, gerçek deneme ve toparlanma ayrı izlendi. 30.000 dönüşümlü çağrı sınandı. |
| Yükseltmesiz yolda bildirilmemiş çözünürlük veya biçim değişikliği | İlk iki gözlemde geçiş yapılmaz. Üçüncü tutarlı görüntüde önceki GPU işi bittiyse kaynaklar yenilenebilir. | 6.000 kararlı geçiş, 90.000 mevcut çıktı ve geçmiş kontrolü geçti. |
| Tek gönderim arayla birden çok değişim | Eski hareket ve derinlik çiftleri iki gönderim boyunca ayrı ayrı tutulur. Atlanan karelerin ilerletemediği bir sayacı bekleme sorunu giderildi. | 6.000 zincirleme boyut değişimi ve ayrı bir testte 6.000 çiftin yaşam süresi kontrol edildi. Yeni bekleme eklenmedi. |

Yeni bir kaynak biçimi, yükseltici veya uzun süreli duraklama algılandığında önceki geçmiş güvenle bırakılır. Duraklama tek başına Alt+Tab ya da yükleme ekranı kanıtı sayılmaz. Kullanıcının kapattığı NR zorla açılmaz. Bellek sınırı ve GPU takılma koruması geçerlidir. İki eski tampon çifti yalnızca hızlı geçişlerde kısa süre birlikte tutulabilir.

[Kaynak ritmi ve geçmiş testleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/continuity212.cpp) · [Boyut değişimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/lemmylevni2/present_skip.cpp.in) · [GPU tamamlanma ve kaynak ömrü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/lemmylevni2/nr_fence.py)

## İşlemci, model hazırlığı ve bellek

| Aynı girdilerle yapılan işlemci testi | 2.1.11 | 2.1.12 |
|---|---:|---:|
| Isınmadan sonra 300.000 durum metni gösteriminde ek metin tahsisi | 1.800.000 | 0 |
| Sahte Vulkan sürücüsünde 256 ACO isabetinde ilave şablon modülü | 256 | 0 |
| Önbelleksiz ilk örnekte şablon modülü | 1 | 1 |
| Eski tamponların bırakılmasıyla yeterli alan açıldığında etkin model | Bırakıldı | Korundu |

Bunlar belirli işlerin sayılarıdır. Oyunun tüm bellek tahsislerini, FPS artışını ya da ilk modelin kaç saniyede hazır olacağını göstermez. Beş görüntü programının altı kullanımında önceden derlenen kod, Windows’un çalışma anında ürettiği kodla bayt düzeyinde eşleşti. WARP hepsini kabul etti. Vulkan optik akış üreticisi de 2.1.11 ile aynı kaynak metnini alıyor.

- **Önbellek** testlerinde kesik kayıtlar, yanlış kart ve sürücü bilgileri, değişmiş veri, sürücü reddi ve başarısız dosya değişimi sınandı. İlk hazırlık ve geçersiz önbellek sonrasındaki derleme gerekebilir.
- **Bellek** testlerinde 6.912 boyut hesabı ve 10.000 baskı, ret ve toparlanma senaryosu geçti. 720p giriş ile 4K hareket ve çıkış yüzeyleri kullanılan örnekte ayrılması öngörülen alan 235,94 MiB oldu. Bu bir bütçe tahminidir. Gerçek tüketim veya tasarruf miktarı ölçülmedi.
- **Günlük** denetiminde 3 iş parçacığında toplam 300.000 çağrı sınandı. OptiScaler.log içinde etkin iş parçacığı başına yaklaşık 15 saniyede bir `NR perf per thread` özeti çıkar. Çağrı sayısı, ortalama ve en uzun mikrosaniye değeri ile yavaş çağrı sayısı verilir. Eşikler CPU için 2 ms, GPU için 8 ms’dir. CPU süreleri beklemeleri de içerir. İç içe süreler toplanmamalıdır. GPU verisi gecikmeli gelebilir.
- **Ayarlar** korunur. Gecikme, kuyruk, VSync, kare çarpanı ve FPS sınırı değiştirilmedi. Güncelleme, kare üretimi veya model hazırlığı için yeni bir bekleme kuralı eklemez.

[Önbellek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/lemmylevni2/cache212.py) · [Bellek](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/lemmylevni2/vram212.py) · [Süre ölçümü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/lemmylevni2/perf212.py) · [Görüntü programları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/present212_warp.cpp)

## Hareket izi, HUD, parlak kenarlar ve renk

1440p ve 2160p WARP karşılaştırmaları geçti. Aşağıdaki ölçümler, kusuru ayrı ayrı göstermek için hazırlanan daha küçük sentetik sahnelerden alındı.

| Deney | 2.1.11 | 2.1.12 |
|---|---:|---:|
| WARP, ani kamera dönüşünde hedef renkten en büyük sapma, 255 üzerinden | 3,461 | 0,037 |
| WARP, parçacık yanındaki sisin parlaklığı, hedef 70 | 103,97 | 69,98 |
| İşlemci, orta kontrastlı doğrusal eğrilerde kalan ek parlaklık | %82,93 | %56,73 |
| İşlemci, orta kontrastlı SDR eğrilerde kalan ek parlaklık | %82,87 | %56,56 |
| İşlemci, 48 yüksek kontrastlı tek piksellik eğride kalan ek parlaklık | %5,75 | %6,31 |

**Ödünleşim.** Düşük değer, yapay parlaklığın daha azının kaldığını gösterir. Filtre ince telleri ve tekil ışık noktalarını korurken en ince yüksek kontrastlı çizgilerde ortalama 0,56 yüzde puan daha fazla parlaklık kaldı. Bu testte işaretlenen piksellerin yaklaşık %0,60’ında müdahale olmadı. Belirsiz kenarlarda ek görüntü okumaları gerekebilir. Bunların ekran kartındaki süresi ölçülmedi.

WARP ek kontrollerinde FP16, R11G11B10 ve RGBA8 biçimlerinin her birinde 36 yüzey sınandı. Orta kontrastlı eğrilerde kalan ortalama ek parlaklık sırasıyla %56,63, %56,63 ve %56,56 oldu. Alfa, maske dışı pikseller, ince teller ve tekil ışıklar kontrol edildi. Bu sonuçlar tam HDR veya PQ çıkışını doğrulamaz.

**Seçenekler.** Parlak kenar filtresi NR sayfasında model seçiminin yanındadır. Yükseltmesiz 8 bit SDR’de geçmiş ve HUD düzeltmeleri için sahneye göre siyah seviyesi veya parlak bölge ve renk koruması, ilgili titreşim azaltma ya da HUD seçeneğiyle kullanılır. Deneysel süreklilik koruması ise uyumlu DX12 oyunlarında yükseltmeden önce devreye girer. Temiz kurulumda bu tercihler kapalıdır.

[Dönüş ve HUD sahnesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/arastirma/renk/sahne/quality212.py) · [Parlak kenar sahneleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/tests/lemmylevni2/halo212.py) · [Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb/lemmylevni/OKU.md)

## Kaynak, paket ve açık sınırlar

- [Değişen dosyalar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/a2fa180418eae5878f8be6e240159ff23c08016c...c3ce96281a32bd9a9a12a50fd21bb0c6003599fb) arasında Continuity.h, AmdBridge.cpp, PresentExperimental.h, MochizukiNrRuntime.cpp, nr_pipeline_binary.hpp, Performance212.h ve GoruntuKoruma.h yer alır. [İlk değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3bb075684c69a83140a4e2522072372bbb841e40), [Vulkan optik akış kaynağı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9c144e992b003a6537be337a7099d4fbdbe2b03f) ve [çift boyut değişimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb) ayrı kaydedildi.
- [Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.12/Lemmylevni-2.1.12-Tam-Kurulum.zip) içinde 1.605 dosya ve tek başlatıcı KUR.bat bulunur. Kurucu 863 eş dosyayı doğrulanmış kopyalardan yeniden oluşturur. Kurulan 2.468 dosyanın 2.455’i aynı kaldı, 13’ü değişti. İki Mochizuki modelini içeren 2.088 NR dosyası ve üç hazır kare üretimi bileşeni 2.1.11 ile birebir aynı. OpenFG ve OpenSR sabit kaynak sürümünden yeniden derlendi. Bu iki bileşenin dosya özetleri değişti.
- Windows kurucusunda 142 kontrol geçti. x86 ve x64 güncelleme ve onarımında önceki INI dosyası bayt bayt korundu. Taslak ve yayımlanan ZIP yeniden indirildi ve paketle birebir karşılaştırıldı.
- [Ayrı biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49911313158) başarısız. Aynı 61 dosyadaki uyarı sayısı 19.800’den 19.795’e indi. Değiştirilen dosyalarda yeni biçim uyarısı saptanmadı.
- ZIP boyutu 416.263.606 bayt. SHA-256 `d5e764376bee6ec9c3b274302128d42b521448f39f73b352cac7d69c658f5242`. Dosya listesi SHA-256 `5695a576cc8e20acd061242c0129ce59f65ca40a72ea4885b5409f0792a98be3`.

Bu sürümde ilk model hazırlığının gerçek süresi, oyun içi mikro takılmalar, fiziksel GPU bellek zirvesi, en yavaş %1’lik karelerin ortalama hızı ve giriş gecikmesi ölçülmedi. Oyuna özgü bir sorunun tamamen çözüldüğü sonucu çıkarılamaz.
