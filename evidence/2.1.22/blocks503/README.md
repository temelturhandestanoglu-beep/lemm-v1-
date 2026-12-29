# #503 hareket izi filtresi · 1×1, 2×2 ve 4×4

**Karar — Mevcut 1×1 yöntemini koru.** Tek kılavuzla temsil edilen 2×2 ve 4×4 hücreler ince ayrıntılarda iz bıraktı. Yalnızca tamamen eş kılavuzları paylaşan iki ek deney ise eğimli yüzeylerde daha fazla veri okudu. Hiçbir aday için RX 9070 XT’de FPS artışı ölçülmedi.

Deney temeli [63312fbb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/63312fbb6eed0e4ce8f803119dc171c88f5ac9be), çalışma dalı `work/lemmylevni-2.1.22-503-blok`. [Ön kayıt](../../../tests/lab222/blocks503/protocol.md) görüntü eşliğini ve hiçbir sahnede yeni hata olmamasını ister. Yalnızca testler, ayrı bir Windows iş akışı ve bu kanıt dosyaları eklendi. Ürün, Sade, model, ayarlar ve gecikme kodu değişmedi. Sürüm oluşturulmadı.

## Piksel karşılaştırması

Özgün [Ghost503.h](../../../OptiScaler/dlssnr/amd/Ghost503.h) içindeki HLSL 1×1 referansı. Adaylar hücrede en yakın geçerli yüzeyi seçiyor. Bir karede hesaplanan hareket, derinlik ve izin kaç kare daha düzeltileceği blok başına saklanıyor. Renk tam boyda kalıyor, ayrı yüzeylere karışmayı önlemek için derinlik ve hareket bir kez daha kontrol ediliyor. [Janblade’in fikrinden](https://github.com/janblade/OptiScaler-F5-DLSSNR-Multipass/pull/503) yararlanan bu deneme doğrudan Lemmylevni’nin 4 karelik düzeltmesini kullanıyor.

15 sentetik sahne × 8 kare. 989.872 piksel gözlemi, 26.899 yeni açılma ve 663.880 hiç kapanmamış kontrol örneği. Hareketten geri yansıtılan görünürlük doğrusu filtre kararından bağımsızdır. Düzeltme sayısı, girişteki yapay NR renginden en az bir RGB kanalında ayrılan piksel sayısıdır. Hata, iz eklenmemiş sentetik hedefe göre yeni açılan alanın ortalama mutlak RGB farkıdır. Her piksel aynı ağırlıkta. Bir piksel ayrı karelerde birden çok kez sayılabilir.

| Yöntem | Yeni yüzeyde düzeltilen | 1×1’in düzelttiği halde kaçan | Kontrolde yanlış değişiklik | 1×1’den farklı piksel | Hatası artan sahne |
|---|---:|---:|---:|---:|---:|
| Mevcut 1×1 | 26.311 (%97,81) | 0 | 0 | 0 | — |
| 2×2 | 22.980 (%85,43) | 3.331 | 3.367 | 17.994 | 12/15 |
| 4×4 | 16.806 (%62,48) | 9.505 | 4.039 | 41.139 | 12/15 |

| Örnek | Açılan | 1×1 | 2×2 | 4×4 |
|---|---:|---:|---:|---:|
| Hizalı dik kenar | 1.344 | 1.344 | 1.344 | 1.344 |
| Hizası kaymış kenar | 1.372 | 1.372 | 1.344 | 672 |
| İnce tel | 343 | 343 | 196 | 56 |
| Bitki | 2.317 | 2.317 | 1.043 | 112 |
| Yön değiştirme | 2.058 | 2.058 | 1.632 | 576 |
| Karartma ve ani parlama | 2.744 | 2.744 | 2.408 | 1.764 |
| Yavaş hareket | 343 | 0 | 0 | 0 |

Hizalı kenar tek başına iyi bir sınama değil. Ön planla yeni açılan arka plan aynı hücreye girince bir yüzeyin geçmişi kayboluyor. Yavaş harekette özgün yöntemin de kaçırdığı 343 örnek var. Eski konumundan ilk kez hareket eden cisimde 245 örnek daha kaçtı. Bu ortak kusurları adaylara yüklemedik. [CPU ham sonucu](cpu.json)

## Sade 2,00 ile ikinci kontrol

Standart CC_SILVER_AARDWOLD ağından daha önce alınmış iki nesneli dizi ve nesnesiz eşlerini tekrar kullandık. [Sıcak renkli kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52131778678) 17985033994, [soğuk renkli kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52140636544) 17989329368. SHA-256, V3 shader çifti, ağ, çalışma gücü, sıra, kare, renk ve derinlik kayıtları denetlendi. Arşivdeki 320×320 RGBA8 sonuçlar FP16’ya çevrildi. Geometriye karşılık gelen giriş rengi, hareket ve derinlik [orijinal sahne tanımından](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/0fd3100e7dde7ee846a47f2370daf38501f117ec/arastirma/sade-v4/mochi/ilkiki/analyze.py) yeniden oluşturuldu. Ağ çalışması sırasında bağlanmayan derinlik, #503 tekrarında ayrı girdi oldu.

Aynı çıktılar, yatay başlangıç 0, 1, 2 ve 3 piksel kaymış olarak 316 piksele kesildi. Ortak iç bölge aynı. Yeniden örnekleme ve yeni ağ çalıştırma yok. Aşağıda ilk görünür karede nesnesiz ikizine RGB ortalama mutlak uzaklık var. Değerler 0–255 ölçeğinde, düşük daha iyi. Bir konum ve sahne başına 15.624 yeni açılan piksel ölçüldü. Nesnesiz eş, yaklaşık referanstır.

| Dizi ve yatay başlangıç | #503 kapalı | 1×1 | 2×2 | 4×4 |
|---|---:|---:|---:|---:|
| Sıcak, 0 | 3,293 | 1,797 | 1,800 | 1,806 |
| Sıcak, 1 | 3,293 | 1,797 | 2,177 | 2,573 |
| Soğuk, 0 | 2,595 | 1,479 | 1,476 | 1,471 |
| Soğuk, 1 | 2,595 | 1,479 | 1,764 | 2,036 |

Soğuk sahnede hizalı sonuç biraz iyileşiyor. Bir piksel kaymayla avantaj kayboluyor. 1×1 sonucu dört hizalamada da aynı. [Bütün hizalamalar ve ikinci kare](silver.json). Bu ikincil kontrol CPU üzerinde koştu. Silver Optimized ağırlıkları, Cronos görüntüsü ve oyun FPS’si burada yok.

## Maliyet

Tam boy RGBA16F çıkış ve iki R32G32_UINT kılavuz için nominal tahsis. Eş boyutlu yüzey, sürücü ve hizalama hariç. Erişim hesabında her kılavuz çifti okuması 4+4 bayt, önceki kılavuz 8, renk 8 bayt. Yazımlar da dahil. Önbellek, grup belleği, dal ayrışması, iki grup bariyeri ve gerçek VRAM trafiği ölçülmedi.

| Yöntem | 1440p MiB | 4K MiB | 120 karede mantıksal bayt | 1×1’e göre |
|---|---:|---:|---:|---:|
| 1×1 | 84,38 | 189,84 | 39.332.432 | — |
| 2×2 | 42,19 | 94,92 | 28.154.920 | −%28,42 |
| 4×4 | 31,64 | 71,19 | 25.193.552 | −%35,95 |

Daha az piksel düzeltmek de bu sayıları azaltıyor. Bellek tasarrufu filtre süresini veya FPS artışını vermez.

## Görüntüyü koruyan ek deney

İlk adaylar elendikten sonra yalnızca paketlenmiş derinlik, hareket ve süre bitlerinin tümü eşitse blok başına tek kılavuz yazdık. Farklıysa her pikselin kendi değeri saklanıyor. Alan tam boy ayrılıyor. Okuyucu önce ilk pikseli kontrol ediyor. Karma hücrelerde ikinci okuma gerekebiliyor.

| Mantıksal doku trafiği, 1×1’e göre | 2×2 tam eşlik | 4×4 tam eşlik |
|---|---:|---:|
| 15 sentetik sahne | −%13,44 | −%13,14 |
| Aynı sahneler, yatay derinlik eğimi ekli | +%12,44 | +%15,62 |
| Standart Silver, dört orijinal dizi | −%15,23 | −%19,02 |

[CPU sayımları](traffic.json). Her blokta atlanan yerlere ayırt edilebilir geçersiz değer yazılarak çözülen kılavuz orijinaliyle karşılaştırıldı. Denenen üç kümede renk farkı sıfır. Gizli maliyetin görüldüğü eğimli yüzeyde hiçbir blok birleştirilemedi. Bu nedenle bu yöntemi de ürüne önermiyoruz.

## Tekrarlama ve sınırlar

[Deney kaynakları](../../../tests/lab222/blocks503) Python 3.12 ve NumPy 2.3.5 ile koştu. Depo kökünde aşağıdaki komutlar kullanılır.

```console
python -IB tests/lab222/blocks503/check.py
python -IB tests/lab222/blocks503/run.py --output cpu.json
python -IB tests/lab222/blocks503/silver.py ARSIV_DIZINI
python -IB tests/lab222/blocks503/traffic.py ARSIV_DIZINI
```

Son iki komutta arşiv dizinindeki ZIP adları GitHub çıktı numaralarıdır. Süresi dolabilecek özel kayıtlar ve ağırlıklar bu dala eklenmedi. Arşiv yoksa `traffic.py` bağımsız olarak ilk iki kümeyi ölçer. Yerel kontrollerde alfa bozulması, sıfırlama karesinde değişim, bir hizalı pikselin kaçması, NaN ve boş düzeltme beklendiği gibi reddedildi.

Windows x64 geliştirici komut isteminde, standart Windows D3D12 ve gerekli Python ortamı ile aşağıdaki komutlar bağımsız karşılaştırma içindir. [Actions iş akışı](../../../.github/workflows/blok503.yml) WARP için ayrıca Microsoft Agility 1.615.1, debug katmanı ve GPU tabanlı doğrulamayı zorunlu tutar.

```bat
cl /nologo /std:c++20 /O2 /EHsc /utf-8 tests\lab222\blocks503\dx12.cpp /Fe:dx12.exe
python -IB tests/lab222/blocks503/run.py --dx12 dx12.exe --output warp.json
python -IB tests/lab222/blocks503/benchmark.py dx12.exe hardware.json
```

Son komut ayrıca fiziksel adaptör gerektirir. Yüksek performanslı adaptörün kimliğini ve 1440p ile 4K için gönderim başına mikrosaniyeyi kaydeder. Beş yöntem, dönüşümlü on sıra. Her beş karede sıfırlama ve ilk geçmiş kullanımı ayrılır. Kopyalama, eşitleme, model, oyun ve FG bu zamanın dışındadır. Yerelde yalnız beşer karelik ölçüm girdileri, ikili düzen ve sıra kontrol edildi. Donanım zaman damgası alınmadı.

FPS kaybının geri kazanılan payı için aynı oyunda #503 kapalı, mevcut 1×1 ve adayın gerçek kare hızları sırasıyla A, B ve C olsun. A−B ölçüm gürültüsünün üstünde ve pozitifse geri kazanım (C−B)/(A−B) olur. [Ölçüm düzeni](../REFERANS.md) ayrıca gerçek derinlik, Silver Optimized, Sade 2,00, ısınma, FG kapalı ve XeFG 2× ayrımı, eşlenmiş turlar, %1 düşük FPS ve P99 gerektirir. Bu dalda oyun paketine aday eklenmedi. WARP üzerinden oyun, gecikme veya Silver Optimized kabulü verilmedi.

## Windows doğrulaması

[Başarılı koşu 52557370262](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52557370262) · [test kodu cb52550c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/cb52550c5136c046e106aadd477f2ba8ac316989) · [WARP ham sonucu](warp.json)

* D3D12 WARP, debug katmanı ve GPU tabanlı doğrulama etkin. 15 sahne, beş yöntem ve 120 ayrı girdi karesiyle 600 kare çıktısı. 360 normal karşılaştırmanın her FP16 kanalı, aynı depolama biçimiyle hesaplanan bağımsız CPU karşılığıyla eşleşti. Ek 240 kare, özgün WARP sonucuyla bit düzeyinde aynı. İş akışının geçmesi, iki küçültülmüş adayın görüntü açısından kabul edildiği anlamına gelmiyor.
* Yeni açılan bölgede 1×1 için ortalama mutlak RGB hatası 0,040693, 2×2 için 0,049822 (+%22,43), 4×4 için 0,067127 (+%64,96). İlk ve kesim kareleri ile alfa değerleri korundu.
* [İlk koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52556681516) mevcut 1×1 ile CPU karşılaştırmasında durdu. [İkinci koşu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52557065203) hizalı dizide en yakına yuvarlamanın 6.125 kanal farkı, sıfıra doğru kesmenin sıfır fark verdiğini gösterdi. Bu koşu ek deneydeki öz yinelemeli okuma nedeniyle derlenemedi. Yardımcı okuma işlevi, kaynak değişimi bittikten sonra eklenerek düzeltildi. WARP için CPU’nun FP16 yazımı eşleştirildi. Eşitlik koşuluna tolerans eklenmedi. CPU raporu en yakına yuvarlamayı ayrıca gösteriyor.
* GitHub çıktı numarası 18160042016, indirilen ZIP’in SHA-256 değeri `40310126e5325e759e040fce9219f10e73035d5eb7f8295f545bb4b87032e248`. Arşiv doğrulandı. Satır sonları LF yapılan JSON’un sahne, toplam, shader özeti, mantıksal erişim ve nominal bellek alanları yerel hesapla tekrar karşılaştırıldı.
