# ASD araştırması · Önceden bilinmeyen ilk grafik durumları

16 Aralık 2026 · [Windows deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49666035708) · [Sınanan kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/cda75f2d9d3a7f8597229587ea9139ece253708c/asd) · [Komutlar ve kanıt](kanit/49666035708-S.txt) · [Ana rapor](RAPOR.md)

**Beş renk biçimini tek dosyada hazırladık.** 960 aday içeren dosya, on sentetik rotadaki 320 isteğin tamamı için referansla aynı AMD çıktı anahtarlarını ve değerlerini içerdi. Yalnızca 224 istek, giriş tanımına da birebir uydu. Aradaki 96 durumu çalışma zamanında önbellek isabeti saymak için yeterli kanıt yok.

[Bir önceki deney](ASAMA-16.md) ilk kullanım maliyetini ayıracak ölçümü hazırladı. Bu deney, ilk istenen grafik durumunu önceden bilmeden neleri hazırlayabileceğimizi ölçüyor. Bu sayfada yalnızca geçici Windows makinesinde üretilen sentetik sonuçlar var. Fiziksel kart, yakalanmış oyun verisi ve kare süresi ölçümü yok.

## Deney nasıl kuruldu?

1. [Seçici](s_plan.py) önceki [O ve O2 deneyinin](ASAMA-15.md) 8 vertex ve 8 pixel shader’ından aynı kapalı kurallarla 24 uyumlu çift üretti. Bağlı kaynak içermeyen bu 16 shader, iki bilinen kök imzası ve sabit girdi düzeni kullanıldı. Önceki deneyden bilinen bu kısıtlar var. Kullanılacak sekiz çift ve sıraları seçiciye verilmedi.
2. Sekiz stratejinin her biri ayrı bir SODB’ye yazıldı. Her aile için her SODB tek bir PSDB’ye derlendi. Ters girdide seçim aynı kaldı. Eksik kayıt ve bozuk kayıt sınırı reddedildi. Seçimler ve dosyalar SHA-256 ile sabitlendikten sonra sıra üretildi. Sonunda özet aynı kaldı.
3. [Rota üreticisi](s_routes.py) ilk sekiz durumda sekiz vertex ve sekiz pixel shader’ının her birini bir kez kullanıyor. Bu, ek UV üreten çiftler dahil 24 uygun eşin tümünün aynı rotada kullanılmasından farklı. Bire bir eşlemeye uygun 16 olasılığın tamamı üretici testinden geçti. Bu koşuda iş kimliğinden elde edilen `11712131951126000260` tohumu tek bir eşleme seçti. Dört çiftte iki gömülü kök aynıydı, dört çiftte farklıydı.
4. On rota aynı çift sırasını kullanıyor. Her rotada ilk 8 istek ile sonraki 24 istek ayrı WARP süreçlerinde yakalandı. Aşamalar, mantıksal ilk ve sonraki durum kümelerini ifade ediyor. Süre ya da önbellek ısınması ölçülmedi. Renk biçimleri ve ayar aileleri önceden tasarlandı. Bu, yeni bir motor üzerinde kör doğrulama sayılmaz.
5. [Bağımsız DirectX kodu](phase4.h) yalnızca shader numaraları ve ayarları aldı. [Karşılaştırma](phase17.py) aynı isteği iki ölçütle inceledi. İlki 764 baytlık grafik tanımının eşitliği. İkincisi her AMD ailesi içinde PSDB çıktı anahtarı, ona bağlı iki değer türü ve içeriklerinin SHA-256 eşitliği. Yakalama başına iki boş aygıt kaydı ayıklandı. Sürücünün grafik durumu aramasında bu tanımı gerçekten bulup bulmayacağı bilinmiyor.

## Sonuçlar

Üç hedefte bütün satırlarda aynı eşleşme sayıları bulundu. Rotalar kontrollü karşılaştırmalar için aynı istekleri kısmen tekrar kullanıyor. 320 sayısı benzersiz PSO sayısı veya bağımsız deneme sayısı değildir. Her rota eşit ağırlıkta.

| Seçim | Aday | Birebir tanım / 320 | İlk anahtar / 80 | Sonraki anahtar / 240 | Toplam anahtar / 320 |
|---|---:|---:|---:|---:|---:|
| compact | 192 | 48 | 24 | 72 | 96 |
| wide | 192 | 64 | 40 | 120 | 160 |
| color | 192 | 80 | 36 | 108 | 144 |
| basic | 384 | 96 | 48 | 144 | 192 |
| merged | 480 | 128 | 56 | 168 | 224 |
| samples | 576 | 160 | 64 | 192 | 256 |
| depth | 864 | 192 | 64 | 192 | 256 |
| formats | 960 | 224 | 80 | 240 | 320 |

**Aynı bütçe, farklı tercihler.** İlk üç satırın her biri 192 kayıt kullanır. `compact` özet sırasındaki 12 çiftin tüm 16 temel durumunu alır. `wide` 24 çiftin tümü için RGBA8 ve FP16’yı yalnız 1× örneklemeyle hazırlar. `color` aynı 1× bütçesinde FP16 yerine 10 bit rengi seçer. Bu rota dağılımında çiftlere yayılmak daha fazla ilk anahtar sağladı. Yine de örnekleme 4× olduğunda iki seçim de hiçbir isteği karşılayamadı. Tek bir tercihin tüm ayarlarda üstün olduğu söylenemez.

**Daha büyük dosyalar.** `basic` 24 çift × 2 renk × 2 örnekleme × 2 karıştırma × 2 derinlik seçeneğini içerir. `merged` buna 10 bit 1× seçeneğini, `samples` ayrıca 10 bit 4× seçeneğini ekler. 384 ve 480 kayıt içeren tek dosyalar, önceki iki ve dört ayrı parçanın anahtar ve değer birleşimlerini birebir korudu. Anahtar kümeleri daha büyük dosyalarda kaybolmadı.

**İki farklı genişletme.** 576 girdinin 288’ine D32 seçeneğini de eklemek 864 girişten yine 576 çıktı anahtarı verdi. Öte yandan BGRA8 ve sRGB seçeneklerini ekleyen `formats` 960 anahtar üretti. Her iki renk biçimi de 1× ve 4× hazırlandı. Hiçbirine daha önceki 576 anahtar yetmedi. Her yeni seçeneğin maliyeti ile ek kapsaması ayrı ayrı ölçülmeli.

### On rotanın ayrıntısı

Her hücrede önce ham tanım, ardından çıktı anahtarı eşleşmesi bulunur. Her iki sayı da 32 istek üzerinden hesaplandı. Son üç strateji arasındaki farkı özellikle 32 bit derinlik ve renk hedefleri ortaya çıkarıyor.

| İstek | 384 temel | 480 birleşik | 576 örnekleme | 864 derinlik | 960 renk |
|---|---:|---:|---:|---:|---:|
| RGBA8 1× | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 |
| RGBA8 4× | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 |
| 10 bit 1× | 0 / 0 | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 |
| 10 bit 4× | 0 / 0 | 0 / 0 | 32 / 32 | 32 / 32 | 32 / 32 |
| Derinlik D24 | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 | 32 / 32 |
| Derinlik D32 | 0 / 32 | 0 / 32 | 0 / 32 | 32 / 32 | 0 / 32 |
| BGRA8 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 32 / 32 |
| sRGB | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 32 / 32 |
| Arka yüz eleme | 0 / 32 | 0 / 32 | 0 / 32 | 0 / 32 | 0 / 32 |
| Ters derinlik | 0 / 32 | 0 / 32 | 0 / 32 | 0 / 32 | 0 / 32 |

Üç denemede D32 yerine D24, arka yüzleri elemek yerine yüz elemenin kapalı olması veya ters derinlik yerine standart derinlik karşılaştırması, ham tanımı değiştirdi. Bu örnekte AMD çıktı anahtarları aynı kaldı. Bu sonuç ayarların görüntü açısından eşdeğer olduğunu göstermez. Oyunun oluşturduğu grafik durumunu değiştirmiyoruz.

## Ortam ve maliyet

Windows Server 2025 Datacenter 26100, `windows-2025`, görüntü `20261207.335.1`, AMD EPYC 9V45, Hyper-V Video, WARP. [İş akışındaki](../.github/workflows/asd.yml) S adımı, önceki laboratuvar tamamlandıktan sonra `python -u "$env:GITHUB_WORKSPACE\asd\phase17.py"` çalıştırır. Her hedef hücresi tek bir PSDB’nin bayt sayısını ve derleyici süresini saniye cinsinden gösterir. Bu süre bir kurulum süresi değildir.

| Yöntem | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| compact | 540.672 | 1.789.952 / 0,1282 | 1.810.432 / 0,1444 | 2.035.712 / 0,1590 |
| wide | 544.768 | 1.806.336 / 0,1486 | 1.810.432 / 0,1549 | 2.035.712 / 0,1914 |
| color | 544.768 | 1.818.624 / 0,1593 | 1.794.048 / 0,1655 | 2.035.712 / 0,2049 |
| basic | 598.016 | 3.633.152 / 0,2384 | 3.600.384 / 0,2366 | 4.055.040 / 0,2677 |
| merged | 618.496 | 4.509.696 / 0,2888 | 4.497.408 / 0,2799 | 5.042.176 / 0,3025 |
| samples | 647.168 | 5.382.144 / 0,3198 | 5.398.528 / 0,3392 | 6.041.600 / 0,3592 |
| depth | 724.992 | 5.398.528 / 0,3843 | 5.390.336 / 0,3736 | 6.053.888 / 0,4143 |
| formats | 741.376 | 8.937.472 / 0,5041 | 8.916.992 / 0,5248 | 10.022.912 / 0,5306 |

Sekiz aday dosyasında 3.840 giriş, 20 referans dosyasında boş aygıt ekleriyle 360 giriş vardı. WARP tekrarında 4.200 oluşturma başarılı, başarısız sayı 0. Üç AMD hedefinde toplam 84 derleme ve 12.600 girdi, 0 ret. Rakamlar tekrarları içerir. Her referans sonunda d3dconfig ayarları sıfırlandı ve uygulama listesi kontrol edildi. S aşamasında D3DSCR kaydı açılmadı.

[A0’daki sürümler, lisanslar ve özetler](RAPOR.md) ve [kaynak bildirimi](NOTICE) geçerli. Yeni bağımlılık yok. Microsoft.Direct3D.D3D12 1.621.0 ve AMD.ASDCompilerPlugin 32.0.32029.2010 ile 32.0.21045.29003 aynı paket özetleriyle çalıştı. Oyun, kurucu ve ana ürün koduna değişiklik yapılmadı.

**[Birleşik ayarlar deneyi](ASAMA-18.md)** eksik kalan üç grafik ayarını giriş tanımına ekleyerek birden fazla özelliğin aynı anda değiştiği istekleri sınar. Eşleşen çıktı anahtarlarından fiziksel önbellek isabeti veya kare süresi tahmin edilemez.
