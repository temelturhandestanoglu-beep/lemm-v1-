# Lemmylevni 2.2.1 · Ortak Hızlı geçiş ve kurulum testleri

> Arşiv kaydı. Bu kurulum yayından kaldırıldı. [Güncel 2.1.17 paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17-ekstrapolasyon)

21 Aralık 2026 · [Kaynak dc3148b](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/dc3148bfe20efb498e0c5aecc302fe87ecb717eb) · [Windows ve Linux doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50809088071) · [Karşılaştırılan 2.2 ana paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/arsiv/2.2/04-iz-karsilastirmasi/README.md)

## Sonuç

**Lemmylevni-2.2.1-Tam-Kurulum.zip** · [Arşiv kaynağı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/lemmylevni-2.2.1-ana) · [Latest ve indirme denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50819492585) · [Paket doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50818328873)

**Lemmylevni 2.2.1**, iki aşamayı dönüşümlü çalıştıran Hızlı 2 Geçiş’te 2,00 ve 3,00 güçte önceki kareden taşınan renk izini azaltmayı amaçlıyor. Ara 1, aynı yayın kaydında Lemmylevni 2.2.1 olarak yayımlandı. ZIP dosyasının adı değişti. İki dosyanın içeriği bayt bayt eşleşti. Bu arşiv kaydının etiketi `lemmylevni-2.2.1-ana`.

| Paket bilgisi | Değer |
|---|---|
| Kaynak dalı | [kaynak/2.2.1-ana](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.2.1-ana) |
| Boyut | 438.489.033 bayt |
| ZIP SHA-256 | `cca67139f96201aad05e59bee3bb9429d2710d88994012016c689419e9faa67a` |
| SHA256SUMS.txt SHA-256 | `6b8bf4d497db459e940ed0ff622025be5a49bb8f5517eb3d1e1c261772358dcd` |

İlk 47 sentetik sahneye dört geniş hareketli yüzey ve bir 4K sahne eklendi. Bu 52 sahnede, girdiler eşitlendikten sonra ölçülen 233.496.576 kanal örneğinin 29.446.089’unda ana 2.2 paketiyle fark vardı. 2.2.1 ile fark kalan örnek sayısı sıfır. Bu sonuç yalnızca testte değiştirilen önceki rengin etkisini ölçüyor.

**Sınırlar** aşağıda ayrıntılı olarak veriliyor. 16 sahneyi ters yönde ve farklı renklerle tekrar çalıştırınca duman sahnesinde dokuz kanal farkı kaldı. Bazı yüzeylerde Gerçek geçişten renk sapması da arttı. Bu iki nedenle “oyunda iz kalmadı” veya “kalite birebir aynı” sonucu çıkarılamaz.

## Oyunda karşılaştırma

1. Oyunu kapatıp ZIP’i boş bir klasöre çıkarın. `KUR.bat` içinden **1 · Kur / güncelle** ile oyunun EXE klasörünü seçin. Mevcut ayarları koruyun.
2. Aynı sahnede ve aynı kamera hareketinde Hızlı 2 Geçiş’i önce 2,00 sonra 3,00 güçle karşılaştırın. Referans olarak karşılık gelen Gerçek geçişleri kullanın.
3. Hareketli karakterin arkasından açılan duvarı, kamera durduğu ilk anı ve nesnenin kendi üzerindeki ince dokuyu ayrı ayrı gözlemleyin.

Kurucu başarısız güncellemeyi otomatik geri almayı dener. **3 · Kaldır** modu kaldırır. Önceki sürüme otomatik geçiş yapmaz. [Önceki paket ve kurulum bilgileri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/ana/evidence/arsiv/2.2/04-iz-karsilastirmasi/README.md) korunuyor.

## İz neden yalnızca Hızlı modda görülebiliyor?

[2.1.17’deki değişiklik](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/11040b225f85fcdbd77bfaad5394466226b853b8) eski hızlı yöntemleri ortak dönüşümlü işleme yöneltti. Ekstrapolasyon güncel karedeki model düzeltmesini güçlendiriyor. Gerçek 2 ve 3 o karede bütün geçişleri tekrar hesaplıyor. Ortak Hızlı ise normal karede bir geçişi hesaplayıp diğerinin düzeltmesini önceki kareden taşıyor. Örneğin kamera karakteri takip ederken arkasından duvar açıldığında, duvarın hareket vektörü sıfır olsa bile eski düzeltme karaktere ait olabiliyor. Bu düzeltme modelin girdisine ve birleşik görüntüye ulaşabiliyor. Bölgesel dengeleme bu etkiyi çevreye yayabiliyor. 3,00 gücü de aynı ikili sonucun üzerine uygulanıyor.

## Ne değişti?

- [Gölgelendirici](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/third_party/mochizuki/windows/shaders/renodx-fast/il.comp) hareketi 18 ve 48 piksel uzaklığında ve ekranın farklı bölümlerindeki sekiz noktada denetliyor. Kesirli harekette bir pikselin şans eseri eşleşmesiyle yetinmeyip 16 × 16 grubun tamamını kontrol ediyor. Büyük bir cismin içindeki benzer vektörleri tek başına kamera hareketi saymıyor. Sıfır vektörlü ışık ve yüzey değişimlerini de denetliyor. Güçlü sabit ayrıntının yakın çevresi güvenilirse ölçülen doku korunuyor. Görüntü kenarında yarım kalan blokların güven hesabı gerçek piksel sayısını kullanıyor.
- Yeni görünen bir yüzey için aynı rengin güvenilir bir ölçümü aranıyor. Uygun örnek yoksa eksik geçiş o karenin model giriş ve çıkışından, parlaklık ve ayrıntı değişiminden tahmin ediliyor. Güvenilmeyen yüzeyin eski rengi modele ve dengeleme hesabına taşınmıyor.
- [RenoDX aşaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/third_party/mochizuki/windows/src/core/nr_renodx.cpp) yalnızca uygun 8 bit SDR yolunda gerçek geçişin ara görüntü yuvarlamasını hesaba katıyor. 10 bit ve FP16 görüntülerde bu yuvarlama yok. Tahmin edilen ikinci geçişte 2,00 üzerindeki güç için kullanılan fark, ilk düzeltme aynı yöndeyse kanal başına en fazla 1/255 değişebiliyor. Bu dengeleme sonraki karenin geçmişine yazılmıyor.
- Yeni model çağrısı, görüntü tamponu veya kullanıcı ayarı eklenmedi. Gerçek geçişler, Ekstrapolasyon, tam sahne derinliğiyle çalışan yol, XeFG zamanlaması, VSync ve kuyruk ayarları korunuyor. Ek komşu okumalarının ve yerel tahminin fiziksel GPU maliyeti ölçülmedi.

## Deney neyi gösteriyor?

Farklı ön plan rengiyle başlayan iki sahnenin girdileri aynı karede eşitleniyor. O noktada geçmiş sıfırlanmıyor. Bundan sonra farklı kalan RGB kanal örnekleri eski rengin etkisini gösteriyor. Çıkışlar aynıysa bu testte o önceki rengin etkisi yok. İki çıkışta da aynı oluşan hatalar bu ölçüme girmez.

Görüntü kalitesi için ayrıca aynı güçteki Gerçek geçişe ortalama mutlak uzaklık ölçüldü. Zamansal hata bu uzaklığın temelini oluşturan işaretli farkın ardışık kareler arasındaki mutlak değişimidir. Her ikisinde de küçük değer tercih edilir. Bunlar birer algısal kalite puanı değildir. Kümelerin ortalaması tek tek her sahnenin iyileştiğini göstermez. Ölçümler 0–255 ölçeğindedir. FP16 için doğrusal değerler 255/2,5375 ile ölçeklenmiştir.

## Önceki denemelerde kaçan durumlar

[İlk aday](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/99cf39b61c673d786b0d1430d42c29f4a968e29a) 31 sahnede sıfır fark verdi. 256 × 144 görüntüdeki sekiz ek sahneye geçince tam ekran mutlak fark toplamı yalnızca %67,36 ve %81,45 azaldı. Bu sırada arka plan hareketine göre izlenen yeni yüzeylerde azalma %99,10 ve %98,95 idi. Yalnızca yeni açılan bölgeye bakmak hatayı gizliyordu. Ayrıca iki cismin kesiştiği bir başka sahnede, sonraki denemelerden birinde 4.282 ve 6.132 farklı kanal kaldı. Kamera doğrulamasına daha geniş çevre kontrolü eklendi. Sonuçlar için kullanılan ek sahneler düzeltme sürecinde de kullanıldı.

## Karşılaştırmalar

[24 standart ve zor sahne](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/README.md) · [7 sürekli hareket sahnesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/CONTINUOUS.md) · [İki ek sekizli](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/HOLDOUT.md)

| Giriş ve küme | Güç | Kanal örneği | Farklı kanal 2.2 | Farklı kanal 2.2.1 | Gerçek geçişe uzaklık 2.2 | 2.2.1 |
|---|---:|---:|---:|---:|---:|---:|
| SDR standart | 2,00 | 4.976.640 | 338.087 | 0 | 0,563465 | 0,45552 |
| SDR standart | 3,00 | 4.976.640 | 287.939 | 0 | 4,860684 | 4,695177 |
| SDR zor | 2,00 | 4.976.640 | 315.351 | 0 | 1,486591 | 0,682815 |
| SDR zor | 3,00 | 4.976.640 | 283.656 | 0 | 6,931728 | 6,390575 |
| SDR sürekli | 2,00 | 2.691.072 | 22.690 | 0 | 0,359921 | 0,137681 |
| SDR sürekli | 3,00 | 2.691.072 | 26.407 | 0 | 2,493832 | 2,390862 |
| FP16 standart | 2,00 | 4.976.640 | 1.451.113 | 0 | 0,367407 | 0,352926 |
| FP16 standart | 3,00 | 4.976.640 | 875.254 | 0 | 4,18745 | 4,063263 |
| FP16 zor | 2,00 | 4.976.640 | 1.556.321 | 0 | 1,354811 | 0,583501 |
| FP16 zor | 3,00 | 4.976.640 | 779.223 | 0 | 7,053847 | 6,447741 |
| FP16 sürekli | 2,00 | 2.691.072 | 74.770 | 0 | 0,139707 | 0,089412 |
| FP16 sürekli | 3,00 | 2.691.072 | 83.902 | 0 | 1,995274 | 1,896443 |
| SDR ışık ve doku | 2,00 | 6.635.520 | 233.435 | 0 | 0,33093518 | 0,27415749 |
| SDR ışık ve doku | 3,00 | 6.635.520 | 325.896 | 0 | 4,05446868 | 4,0033971 |
| SDR kesişme ve gölge | 2,00 | 6.635.520 | 159.100 | 0 | 0,29213995 | 0,16256525 |
| SDR kesişme ve gölge | 3,00 | 6.635.520 | 158.073 | 0 | 2,73440906 | 2,72570002 |

İlk 47 sahnede 77.119.488 kanal örneğinin 6.971.217 tanesi 2.2 ile geçmişe duyarlıydı. 2.2.1’deki sayı 0. Bu sayıma farklı çözünürlük ve filtreler girdi. 4K testi ve model geçmişini ayrıca okuyan filtreler bu toplamın dışında.

### Zamansal hata

| Küme | Güç | 2.2 | 2.2.1 |
|---|---:|---:|---:|
| SDR sürekli | 2,00 | 0,507100 | 0,192298 |
| SDR sürekli | 3,00 | 0,818661 | 0,639034 |
| FP16 sürekli | 2,00 | 0,191925 | 0,078655 |
| FP16 sürekli | 3,00 | 0,484366 | 0,356489 |
| SDR ışık ve doku | 2,00 | 0,24161517 | 0,14826158 |
| SDR ışık ve doku | 3,00 | 0,73346948 | 0,61871080 |
| SDR kesişme ve gölge | 2,00 | 0,27717889 | 0,15004274 |
| SDR kesişme ve gölge | 3,00 | 0,59156412 | 0,56730313 |

### Arka planı izleyen ölçüm

İlk ek sekizlide kontrol sahnesi iki gruptan da çıkarıldı. Ekranda aynı konumu koruyan 73.458 ve arka plan hareketiyle taşınan 77.994 kanal örneğinde farklı kalan sayılar aşağıdadır. İkinci ölçüm sabit nişangâhı dışarıda bırakır.

| Güç | Aynı ekran noktası 2.2 | 2.2.1 | Taşınan bölge 2.2 | 2.2.1 |
|---|---:|---:|---:|---:|
| 2,00 | 13.808 | 0 | 14.065 | 0 |
| 3,00 | 13.003 | 0 | 13.313 | 0 |

### Model girişindeki geçmiş

[İki ek filtrede](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dc3148bfe20efb498e0c5aecc302fe87ecb717eb/tests/fast_surface/HISTORY.md) önceki görüntünün ağırlığı %0 ile %8 arasında değişir. Her satırda 848.778 yeni yüzey ve 9.953.280 tam ekran kanal örneği vardır. Bu ağırlık sentetik bir seçimdir. Eğitimli ağın geçmişe duyarlılığı bilinmiyor.

| Giriş | Güç | Yeni yüzey 2.2 | 2.2.1 | Tüm ekran 2.2 | 2.2.1 | En büyük fark |
|---|---:|---:|---:|---:|---:|---:|
| SDR | 2,00 | 131.295 | 0 | 784.661 | 0 | 0,0 |
| SDR | 3,00 | 141.588 | 0 | 730.723 | 0 | 0,0 |
| FP16 | 2,00 | 599.230 | 0 | 3.626.420 | 0 | 0,0 |
| FP16 | 3,00 | 553.804 | 0 | 2.700.389 | 0 | 0,0 |

## 3840 × 2160

[Geniş yüzey testindeki tüm değerler ve tekrar komutları](UHD.md)

4K’daki iki bağımsız çalıştırmada da her güç için 74.649.600 kanal örneği karşılaştırıldı. Tekrarı toplam sayıya ikinci defa eklemedik.

| Güç | Geçmiş etkisi 2.2 | 2.2.1 | Gerçek geçişe uzaklık 2.2 → 2.2.1 | Zamansal hata 2.2 → 2.2.1 |
|---|---:|---:|---:|---:|
| 2,00 | 10.855.119 | 0 | 0,284502 → 0,263381 | 0,441917 → 0,272622 |
| 3,00 | 10.191.629 | 0 | 5,188328 → 5,258913 | 1,020220 → 0,945717 |

Açılan zeminde Gerçek geçişle en büyük fark 2,00 gücünde 10’dan 2’ye, 3,00 gücünde 19’dan 13’e düştü. Nesnenin kendi içindeki ortalama renk sapması iki güçte de arttı. Karelerin tamamında 3,00 gücünde ortalama renk sapması arttı.

## Rengi ve yönü değiştirilmiş 16 sahne

Kod sabitlendikten sonra iki ek sekizli üzerinde yatay yön tersine çevrildi. Hareket vektörlerinin yatay işareti değiştirildi. Her iki RGB girdisi (255−B, 255−R, 255−G) sırasına dönüştürüldü. Bu tekrarlar 52 sahnenin toplamına katılmadı. Her satırda 6.635.520 kanal örneği karşılaştırıldı. Her iki güçte de Ekstrapolasyon’da fark sıfırdı.

| Küme | Güç | Geçmiş etkisi 2.2 | 2.2.1 | Mutlak fark toplamında azalma | Gerçek geçişe uzaklık 2.2 → 2.2.1 | Zamansal hata 2.2 → 2.2.1 |
|---|---:|---:|---:|---:|---:|---:|
| Kesişme ve gölge | 2,00 | 173.497 | 0 | %100 | 0,299846 → 0,301852 | 0,297624 → 0,224251 |
| Kesişme ve gölge | 3,00 | 173.899 | 0 | %100 | 2,401363 → 2,413983 | 0,550118 → 0,510772 |
| Işık ve doku | 2,00 | 607.362 | 0 | %100 | 0,422971 → 0,309098 | 0,258672 → 0,188828 |
| Işık ve doku | 3,00 | 273.560 | 9 | %99,99834 | 2,627248 → 2,680178 | 0,808930 → 0,801001 |

Dört tekrarda geçmiş farkı toplamının en az %95 azalması ve zamansal hatanın artmaması koşulları sağlandı. Sıfır fark koşulu son satırda sağlanmadı. Dokuz fark da duman sahnesindeki ilk eşit karede mavi kanalda birer seviye çıktı. Renk hatasının artmaması koşulu ilk iki satır ile son satırda sağlanmadı. 2.2.1’de bu sonuçlar korunuyor.

<details>
<summary>Renk ve yön değişimi için uygulanan deney kodu</summary>

2.2.1’in kaynak kökünde iki gölgelendirici klasörünü sırasıyla 2.2 ve 2.2.1 olarak verin. Kontrol sonuçları tek tek yazılır. Kod bir başarısızlıktan sonra diğer ölçümleri toplamaya devam eder.

```python
import argparse, hashlib, os, sys, tempfile
from pathlib import Path
import numpy as np

sys.path.insert(0, 'tests/fast_surface')
import compare, holdout, blind

p = argparse.ArgumentParser()
p.add_argument('previous', type=Path)
p.add_argument('candidate', type=Path)
args = p.parse_args()
args.paths, args.jobs = ['fast'], 2
for key in list(os.environ):
    if key.startswith('NR_IL_'):
        del os.environ[key]
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    compare.build(d, dimensions=(256,144,15,9), shader=compare.HERE/'tone.comp', filters=('tone','alternate'))
    for src in (blind, holdout):
        file = d/'frames.bin'
        src.generate(file)
        x = np.fromfile(file, 'u1').reshape(9,15,4,144,256,4)
        x = x[...,::-1,:].copy()
        x[:,:,2].view('<f2')[...,0] *= -1
        colors = x[:,:,:2,:,:,:3]
        colors[...] = 255-colors[..., [2,0,1]]
        x.tofile(file)
        print(src.__name__, hashlib.sha256(x).hexdigest())
        del x, colors
        compare.simulate(d,args,filters=('tone',),references=('real','ext'))
        holdout.report(d,None,False,src.NAMES)
```

</details>

## Kararlılık ve sınırlar

- [2.2’den değişen tüm dosyalar ve dört kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/0aecc09b881b8f6affc7eed37ff85fecc9399431...dc3148bfe20efb498e0c5aecc302fe87ecb717eb). Görüntü işlemleri `il.comp` ve `nr_renodx.cpp` içindedir. OptiScaler tarafında `resource.h` ve `AmdMfg22.inl` yalnızca sürüm kimliğini ve günlük yazısını günceller. Kalan değişiklikler paketleme, sürüm metinleri, doğrulama ve testlerdir.
- İki Vulkan filtresinde 2,00 referansıyla eşleşme sağlandı. Her filtrede 2.958.336 tam görüntü pikseli, kamera kaydırmasında 50.544 iç bölge pikseli ve güç ayarını 2,00’a geri alınca 1.382.400 piksel denetlendi. 26 sabit görüntüde değişiklik saptanmadı. Hareket vektörlerinin bir ila üç kare kaybolması, geçersiz vektörler, derinlik kılavuzu ve ters yön testleri geçti.
- [Önceki adayın CI testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50806339011) ikinci filtrede hareketli sahne renk hatası arttığı için başarısız oldu. 2.2.1’de aynı yerel testte renk hatası 0,589982’den 0,496270’e düştü. Tarihî karşılaştırma sınırı 0,531764 idi. Zamansal hata 0,486535 ile 0,602090 sınırının altında kaldı. Sınırlar değiştirilmedi.
- 2.240 Gerçek–Hızlı–Gerçek geçişi ve 67.200 güç değişimi sınandı. Yerel AddressSanitizer ve UndefinedBehaviorSanitizer testlerinde sızıntı denetimi kapalıydı. Bozuk paket denetimi 60 kasıtlı bozuk örneğin tamamını reddetti.
- [Ürün doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50809088071) ve [yayın paketi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50818328873) aynı içerik listesini doğruladı. İki Mochizuki modeli 2.2 ana paketinden sağlandı. Temiz kurulum ve güncelleme iki Windows çalışmasında denendi. [İlk yayın çalışmasında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50811377487) kurulum ve arşiv doğrulaması geçti. Günlükten içerik özetini okuma denetimi başarısız olunca taslak açılmadı. İki kayıtta aynı içerik özeti bağımsız olarak doğrulandı. Yükleme bu sabit özetle yeniden başlatıldı. Aynı ürün çıktılarından oluşturulan arşivin dosya bazında SHA-256 ve CRC denetimleri tekrarlandı. [Ayrı clang-format denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50809087946) eski OptiScaler dosyalarında başarısız. Çıktıdaki dosyalardan hiçbiri bu değişiklik listesinde yok.

Bu ölçümler yazılımsal Vulkan üzerinde gerçek RenoDX aşaması ve sentetik filtrelerle yapıldı. Gerçek Mochizuki ağı, RX 9070 XT, oyun, kare üretimi, hareketten ekrana toplam gecikme ve gerçek kare hızına etki ölçülmedi. Oyun içinde gözle görülen toplam izdeki azalma bilinmiyor.

| Derlenen dosya | SHA-256 |
|---|---|
| `renodx_il.spv` | `aee9b9e65f4bb8c62623628b6d71dd0daee66256573e290d18ca75d94944b60f` |
| `renodx_il_ga.spv` | `6c413d4471ebb27627fb2322441fd901c976736f5025274b7b6a065d9abf49b8` |
