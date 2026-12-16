# Lemmylevni 2.1.13 · Sürüm doğrulaması

17 Aralık 2026 · [Tek parça tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.13/Lemmylevni-2.1.13-Tam-Kurulum.zip) · [Sürüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.13) · [Derleme ve testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390615) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49931001943)

Karşılaştırma, [2.1.12](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb) ile [2.1.13](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c) arasındadır. [Dosya farkları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/c3ce96281a32bd9a9a12a50fd21bb0c6003599fb...b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c) ve [önceki oyun kayıtları](../README.md) ayrı tutuldu. Aşağıdaki işlem sayıları ve yapay sahneler, gerçek oyunda ölçülmüş FPS veya gecikme değerleri değildir.

## Kapsam

Gecikme ayarları, VSync, kare çarpanı, FPS sınırı ve kuyruk ayarları korundu. ASD ve oyunların shader derlemesi kapsam dışı. Yeni bir anahtar gerekmiyor. İsteğe bağlı görüntü korumaları kullanıcının tercihine bağlı kalıyor.

## Kare üretimi ve eski oyun köprüsü

| Sınama | 2.1.12 | 2.1.13 |
|---|---:|---:|
| Biçim geçişinden ve 10 karelik korumadan sonra reddedilen tampon | 4/4 | 0/4 |
| Aynı geçişte bekleme hedefi yazımı | 2 | 1 |
| 100 bin kararlı D3D9 karesinde oluşturulan sorgu nesnesi | 100.000 | 1 |
| 400 bin kopya beklemesinde toplam hazır olma sorgusu | 6.600.000 | 6.600.000 |
| Sürücüye gönderime izin veren sorgu | 6.600.000 | 1.000.000 |
| Satırları bitişik 4K karede bellek kopyalama çağrısı | 2.160 | 1 |

- [XeFG sınaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c/tests/lemmylevni2/fg213.py) 20.000 biçim geçişi ve 1 milyon gönderimi simüle etti. 51.550 eksik veri olayı ile 17.082 toparlanma görüldü. Aynı geçişte 10 karelik güvenlik süresi kısaltılmadı. Ayrı 30 FPS ×2 denemesinde 1 milyon kararlı kare boyunca gereksiz çarpan ayarı veya duraklama görülmedi.
- [Köprü sınaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c/tests/lemmylevni2/bridge213.py) zaman aşımı, aygıt kaybı, 4.096 kaynak bırakma ve 70 sıkı ya da dolgulu kopya örneğini içeriyor. Gönderime izin veren çağrı sayısı, sürücünün gerçekte kaç kez işi gönderdiğini göstermez. Tekrarlanan gönderime bağımlı bir sürücü daha fazla yoklama yapabilir.
- 142 korunan dosyadan 125’i ilk karşılaştırma kaynağıyla aynı. Önceki sürümlerdeki değişiklikler dahil 17 dosyanın onaylı özetleri karşılaştırıldı. Altı dosyadaki yeni düzenlemeler tersine çevrilerek 2.1.12 içeriği yeniden üretildi. İki yeni yardımcı başlık ayrıca sabitlendi. F5 ve kilitli HUD bölümleri korundu.

## Ek yük denemeleri

Ek yerel sınamalarda aynı kaynakla daha fazla döngü çalıştırıldı. Aşağıdaki sonuçlar süreç içinde üretilen deneme çağrılarıdır. Saatlerce açık kalmış bir oyun oturumunun bellek ve sıcaklık davranışını ölçmez.

- 10 milyon XeFG gönderiminde 515.465 eksik veri olayı, 170.798 toparlanma ve 32 bit kare numarasının başa dönmesi sınandı.
- Beş milyon iptal ve bellek bırakma döngüsü, beş milyon eşzamanlı kare olayı ve üç milyon zamanlayıcı yuvası okuması geçti.
- Ek 1,2 milyon köprü denemesinde hazır olma için 1 ile 8 arasında gönderim izni isteyen bir sürücü taklit edildi. 8.760 hata, 240 zaman aşımı koşulu ve 16.902 sıfırlama eklendi. Eski ve yeni yolun sonuçları eşleşti. İzinli istek sayısı 159.517.379’dan 20.855.390’a indi. Toplam yoklama ise 159.517.379’dan 162.165.879’a çıktı. En olumsuz örnekte 49 ek yoklama görüldü. Bu sonuçlar gerçek işlemci süresindeki değişimi göstermez.

## Uzun kare aralıkları

[Ölçüm testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c/tests/lemmylevni2/events213.py) 2.880 yapay aralığa 54,67 ms, 71,14 ms ve 112,27 ms değerlerini ekledi. Üçü de birer kez sayıldı. p99 üst sınırı 28,25 ms, p99,9 üst sınırı 54,75 ms çıktı. En uzun aralığın iki yanındaki kareler ayrı izlendi. İki iş parçacığından gelen 500.000 çağrı ve D3D12 zamanlayıcısının sahte okuma tamponuyla 100.000 çevrimi sınandı. Yeni GPU sorgusu veya bekleme eklenmedi.

`LemmyFrame213` günlüklerinde `series=XeFG-input` sağlayıcıya giren kareleri gösterir. NR çağrıları aynı kareyle güvenilir biçimde birleştirilemezse ayrı serilere gider. İç içe süreleri toplamayın. `prev_id` ve `peak_id` en uzun aralığın iki ucudur. Süreler mikrosaniye cinsindendir. `dropped_total` eşzamanlı erişim yüzünden atlanan ölçüm girişimlerini sayar. Oyun karesi kaybı anlamına gelmez.

GPU örneği sorgu yuvasıyla eşleştirilir. Ek bekleme olmadığı için GPU çok gerideyse yuvada daha eski bir değer bulunabilir. Yalnızca yaklaşık tanı verisidir. Uzun bir aralık yükleme, menü, duraklatma veya oyun içi işlem yüzünden de oluşabilir. Kayıt tek başına neden göstermez.

## Mochizuki ve bellek

- [Model deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c/tests/lemmylevni2/model213.py) 64 ilk yükleme ve 4.032 önbellek isabetini kapsıyor. Şablon açılışı 8.192’den 4.096’ya indi. 64 ek tam kopya kalktı. 400 dosyalık yapay kümede ilk okumada açılan dosya sayısı 400’den 4’e, 1.000 değişmemiş taramada yeniden okuma 1.000’den sıfıra indi. Eş boyutlu değişiklik, bozuk ve kesik kayıtlar da denendi.
- [Bellek ömrü testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c/tests/lemmylevni2/memory213.py) 100.000 iptal ve kaynak boşaltma döngüsü, aygıt kaybı ve kısmi hatalar içeriyor. Üretici henüz bitmemişken 100.000 yoklamada gereksiz Vulkan sayaç okuması yapılmadı. 33.554.449 baytlık deneme dosyasının doğrulamasında en büyük okuma bloğu 65.536 bayttı.
- İlk adayda komut listesi bölünemediğinde, daha sonraki işin tamamlanması eski D3D12 kaynaklarını erken bıraktırabiliyordu. Düzeltme sonrası üç hata dizisinde de yedi kaynağın tamamı korundu. Sonraki, izlenebilen işler normal biçimde serbest bırakıldı. Çalıştırılıp çalıştırılmadığı belirlenemeyen listeye ait kopyalar güvenli oturum kapanışına kadar tutulabilir. Bu istisnada bellekte kalma süresi artabilir.

## Görüntü

[Windows WARP ile 1440p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390615/job/153881702621) ve [2160p](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390615/job/153881702955) koşularında seçenekler kapalıyken karşılaştırılan RGBA çıktıları referansla aynıydı. 3.200 yol ve ayar birleşimi denetlendi. Ek sahneler ayrı, küçük test görüntüleridir.

| Ek WARP deneyi | 2.1.12 | 2.1.13 |
|---|---:|---:|
| Yerel dönüşte en yüksek renk hatası, 0–255 kod ölçeği | 3,461 | 0,037 |
| Parçacığın yanındaki kırmızı kanal, hedef 70 | 103,967 | 69,976 |

İki altyazı örneği, görüntünün alfa kanalı ve yakınında hareket olmayan denetim bölgeleri de sınandı. Üç biçimde 48’er eğri ve 24’er küçük ışık örneği işlendi. Bu özel sahnelerde tek piksellik eğrilerde tamamen atlanan piksel görülmedi. Eklenen parlaklığın ortalama %5,74’ü FP16 ve R11 yüzeylerde, %4,76’sı 8 bit yüzeyde kaldı.

10 bit SDR denemesinde parlak bölgelerdeki ortalama mutlak hata 0–1.023 ölçeğinde işlenmemiş örnekte 88, mevcut ton ve renk düzeltmesiyle 57,772 ve yalnız laboratuvarda açılan birleşik sahne filtresiyle 50,221 oldu. Bu değerler FP16 okumasının kod düzeylerine çevrilmesiyle elde edildi. Ürün yolunda sahne ve zamansal filtrelerin devre dışı kalması, PQ ve sınırlı aralık reddi, dört alfa düzeyi ve denetim rampasındaki iki düşük bit doğrulandı.

### Eğri kenarlarda kalan hata

Ayrı bir işlemci benzetiminde her sürüm için aynı 4.096 eğriyi kullandım. NumPy üreteci 20261217 ile başlatıldı. 234 × 234 doğrusal yüzeyde yarıçap 8–86 piksel, en boy katsayısı 0,8–1,55, açı 0–π, alt piksel konumu her eksende ±0,5 seçildi. Kaynak parlaklıkları 0,125 ve 4, eklenen yapay hale 0,75’ti. Tabloda filtrenin hiç azaltmadığı pikseller ile her eğrideki ortalama fazla parlaklık oranının grup ortalaması yer alıyor.

| Yaklaşık çizgi kalınlığı | Denenen piksel | 2.1.12 kaçırılan | 2.1.13 kaçırılan | Kalan fazla parlaklık |
|---|---:|---:|---:|---:|
| 1 piksel | 269.660 | 3.419 | 959 | %7,38 → %6,48 |
| 1,5 piksel | 406.219 | 143 | 122 | %5,90 → %5,90 |
| 2 piksel | 539.309 | 50 | 50 | %5,79 → %5,79 |
| 3 piksel | 806.296 | 7.878 | 7.878 | %6,66 → %6,66 |

Ek 1.024 eğrilik ikinci kümede de tek piksel grubunda 67.209 pikselden kaçırılanların sayısı 912’den 272’ye düştü. Eğri dışındaki renkler aynı kaldı. Ayrı gürültü denemesinde sürüm başına 4.915.200 piksel için çıktı bileşenleri kaynakla NR arasındaki sınırlar içinde kaldı. Gerçek oyunlarda tüm halelerin kaybolacağı sonucuna varılamaz.

### Hareket ve renk

- İşlemci benzetiminde yerel hareket yönü tersine dönerken önceki kareden etkilenmeyi sürdüren 54 örnek sıfıra indi. 131.585 uyumlu veya hareketsiz örnek ve 512.000 sabit arayüz örneği korundu. Düşük kontrastlı yeni arayüz ayrıntılarının korunması bir kare gecikebilir.
- Parlak kenar düzeltmesi iki mevcut örneğin yönünü değiştiriyor. Ek tam ekran geçişi yok. Sahne filtresi koşula bağlı ek okumalar yapabiliyor. Fiziksel GPU maliyeti ölçülmedi.
- 10 bit SDR için 1.024 kod ve dört alfa düzeyi sınandı. Son renk farkını 1/255 adımına yuvarlayan formül, denenen 41 farklı düzeltmeyi 11 seviyeye indirdi. En büyük hata iki RGB10 kodu oldu. Bu nedenle yeni sahne ve zamansal korumalar 10 bit SDR’ye açılmadı. HDR doğrulaması yapılmadı.

## Paket ve doğrulama

- ZIP’te 1.605 girdi ve tek başlatıcı `KUR.bat` bulunuyor. Kurucu 863 eş dosyayı doğrulanmış kopyalardan yeniden oluşturuyor. Kurulan 2.468 dosyanın 2.455’i aynı kaldı, 13’ü değişti. Dosya eklenmedi veya çıkarılmadı. İki Mochizuki modelini içeren 2.088 NR dosyası ve üç hazır kare üretimi bileşeni 2.1.12 ile birebir aynı. XeFG geçiş düzeltmesi OptiScaler içindedir. OpenFG ve OpenSR aynı sabit kaynak sürümünden yeniden derlendi, dosya özetleri farklı.
- Windows PowerShell 5.1 ile x86 ve x64 için temiz kurulum, güncelleme, onarım ve kaldırma dahil 142 kontrol geçti. Güncelleme ve onarımda önceki INI bayt bayt korundu. Yeni varsayılan INI’de yalnız sürüm bilgisi değişti.
- Paket yeniden oluşturuldu. Dosya listesi, tekil yollar, CRC ve içerik özetleri karşılaştırıldı. Hem taslak hem yayımlanmış ZIP yeniden indirildi ve kaynak paketle eşleşti.
- [Ayrı biçim denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49927390656) başarısız oldu. 2.1.12 ile 2.1.13’te aynı 61 dosyada toplam 19.795 biçim uyarısı var. Dosya başına sayılar değişmedi.
- Boyut 416.272.997 bayt. ZIP SHA-256 `e0b362ece26ad5b1fcb6e5fefb86c8174cb6341285f2b0e7ab5d2c6124483448`. İçerik listesi SHA-256 `f0e683fa7b9496726771641928fe5a4df7800047b190730189d137035c1d16d4`.

Fiziksel RX 9070 XT’de ilk yükleme süresi, en yüksek VRAM kullanımı, FPS, mikro takılma, giriş gecikmesi ve oyun görüntüsü ölçülmedi. Bu sürüm için belirli bir oyunda sorunların tümüyle çözüldüğü iddia edilmiyor.
