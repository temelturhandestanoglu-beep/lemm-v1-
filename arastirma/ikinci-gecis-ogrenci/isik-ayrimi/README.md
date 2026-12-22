# Komşu · Sade'nin ilk iki karesinde renk izi

22 Aralık 2026 · Yalnız araştırma · 2.1.17 Ekstrapolasyon, 470134b9

**Karar.** Komşu, Sade'ye karşı önceden kaydedilen beş koşulu da geçti. İlk iki karede eski nesnenin rengine kayan alan %32,49, yönsüz fark şiddeti %27,00 azaldı. Yedi karedeki düşüşler sırasıyla %19,94 ve %18,35. Komşu, Ekstrapolasyon'u geçme koşulunu karşılamadı. Ürün için mevcut ayarlar korunmalı.

Ölçümler yapay sahnelerden geliyor. İki farklı geçmişin aynı görüntüye geldiği yerdeki fark iz göstergesidir. Yüzdeler sabit kalan açılmış arka plan noktalarına aittir. Tam kare ve renk için düşük değer Gerçek 2'ye yakınlık anlamına gelir. Oynama, referans hatasının hareketle hizalanmış değişimidir. Tüm sütunlarda düşük daha iyi.

| Yöntem | İlk iki kare eski renk % | İlk iki şiddet | 1–7 eski renk % | Tam kare kod | Renk kod | Oynama kod |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ortak Hızlı | 14,387 | 2,013 | 6,947 | 4,188 | 3,347 | 1,959 |
| Sade | 12,644 | 1,608 | 5,903 | 3,737 | 2,982 | 1,671 |
| Komşu | 8,535 | 1,174 | 4,725 | 3,766 | 2,987 | 1,689 |
| Ekstrapolasyon | 9,772 | 1,008 | 4,782 | 5,090 | 3,718 | 1,487 |
| Gerçek 2 | 8,722 | 0,859 | 4,078 | 1,761 | 1,567 | 0,885 |
| Çift akış | 9,897 | 1,600 | 5,078 | 3,795 | 2,957 | 1,660 |

Gerçek 2 satırı iki ayrı referansa göre bağımsız bir tekrarın farkıdır. 0 tohumlu Ekstrapolasyon ve Gerçek 2 ekran çıktıları kalite hedeflerinden ayrıdır.

## Ekstrapolasyon'u geçti mi?

**Hayır.** İlk iki karenin eski renk alanında Komşu daha düşük ortalama verdi. Sahne bazında Ekstrapolasyon beş, Komşu iki kez önde. Bir eşitlik var. Yönsüz şiddette Ekstrapolasyon sekiz sahnenin yedisinde daha düşük. Tam karede ise Komşu beşinde daha yakın.

| İlk iki kare | Komşu eski renk | Ekstrapolasyon eski renk | Komşu şiddet | Ekstrapolasyon şiddet |
|---|---:|---:|---:|---:|
| Sekiz sahne | %8,54 | %9,77 | 1,174 | 1,008 |
| Yalnız 45, doygun şeritler | %40,81 | %64,95 | 5,432 | 6,396 |
| 45 olmadan | %3,92 | %1,89 | 0,565 | 0,238 |

Bu nedenle sekizli ortalamada görülen alan üstünlüğü güvenilir bir genel üstünlük sayılmaz. [Sahne çıkarma tablosu](lab/contrast.csv) her örneği ayrı dışarıda bırakır. Ekstrapolasyon'un [1009 başlangıcıyla ek denetiminde](lab/seed_check.csv) ilk iki karenin eski renk ortalaması %12,10, şiddeti 1,041 çıktı. 45'te alan %75,57. Ek tohum karar için kullanılmadı.

## İki ayrı ağ akışıyla denetim

[Ayrı tanı deneyi](lab/IKINCI.md) ilk iki karede işaretli pikseli doğrudan bağımsız Ekstrapolasyon akışından, kalanını Sade'den aldı. İlk iki karede eski renk alanı %9,90'a indi ancak yalnız 5/8 sahnede Sade'yi geçti. Gerekli en az 6 sahneydi. Şiddet 1,608 → 1,600. Doğru birinci geçiş hazır olsa bile bu sert bölge değişimi tek başına yeterli olmadı. Bu deney iki ağ akışına ihtiyaç duyuyor.

## Ne değişti?

Önceki Bölgesel kuralında güvene dayalı açılma işareti ışık değişimlerinde de devreye girebiliyordu. Yeni kural, iki güncel piksel hareketle geriye taşındığında aynı eski pikseli istiyorsa eski renge daha uzak olanı işaretliyor. İlk iki karede benzer renk ve hareketi olan komşuların o anki düzeltmelerini kullanıyor. Üçüncü kareden sonra o nokta yeni bir açılma yaşamazsa Sade'ye dönüyor. Düzenleme ağa geri gitmiyor. İlk sıfırlamada iki ölçüm, sonraki her karede tek ağ ölçümü var.

Sabit algoritma [gate.py](lab/gate.py), yazılımsal Vulkan karşılığı [replay.comp](lab/vk/replay.comp). [Ön kayıt](KURAL.md) puanlama öncesi [a44202a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/a44202a302e757feacb475b33f89947b9772cc38) ile yapıldı. O sırada ortak ağ yanıtlarının üretimi sürüyordu. Tek ana aday Komşu, iki tanı kontrolü Kapılı ve Kısa. Sonuçlara göre aday değiştirilmedi.

## Sonucu birkaç sahne mi taşıyor?

- Başlangıçta B ölçülünce ilk iki karenin eski renk alanı %12,06'dan %8,20'ye, A ölçülünce %13,23'ten %8,87'ye indi. İlk kare %10,91 → %6,78, ikinci kare %14,37 → %10,29. 3–7. karede fark çok küçük (%3,206 → %3,201).
- 40, 41, 42, 44, 45 ve 46'da azaldı. 43 ve 47'de sırasıyla 0,014 ve 0,390 puan arttı. Tek tek birer sahne çıkarıldığında azalma %24,93–43,17 aralığında kalıyor. Ortanca fark −2,24 puan.
- 44 ve 45, azalma görülen sahnelerdeki toplam düşüşün %73,6'sını sağladı. İkisi birden çıkarılınca kalan altı sahnenin ortalaması %4,82 → %3,42. Bu %28,95 düşüş, mutlak fark 1,39 puan. Diğer altı sahnede de iyileşme sürüyor. Mutlak kazanç belirgin biçimde küçülüyor.
- [Duyarlılık tablosundaki](lab/sensitivity.csv) son sütun, sahne farklarının işaretlerinin tüm 256 olası değişimiyle yapılan iki yönlü betimsel kontrol. Sahneler yapay olduğu için buradan oyunlardaki başarı olasılığı çıkarılamaz.

## Bedeli ve kötü örnekler

- Sade'ye göre tam kare hatası %0,77, renk hatası %0,17, hareketle hizalanmış hata oynaması %1,03 arttı. Ortalamalar ön kayıttaki sınırlar içinde. Tam karede Sade 8 sahnenin 6'sında önde. 44'te hata 3,587 → 3,786 kod.
- İlk iki karede ikizlerin yönsüz fark şiddeti %27,0 azaldı. Aynı noktaların yerel Gerçek 2 hatası 4,792 → 4,445 kod. Bunun yanında ters renk yönündeki alan %4,69 → %5,34 ve yatay fark hatası 2,352 → 2,480 kod oldu. İnce kenarlarda bozulma riski var. Yatay fark hatası tek başına bulanıklık kanıtı sayılmaz.
- Nesneli ve nesnesiz eşlerde açılan yerin ham şiddeti 5,675 → 5,086, kontrol 4,427 → 4,409. Kontrol kötüleşmedi. İki şiddetin farkı 1,248 → 0,677. Gerçek izi yalnız bu çıkarmayla ölçmek yanıltabilir. Eş uzaklık, aynı doku ve ışık anlamına gelmez.
- Önceki 20–29 geliştirme dizilerinde ilk iki kare %17,03 → %14,97. 8/10 iyileşme var ama 26'daki siyah beyaz siluette %1,79 → %14,41. İlk karenin B sırasında %4,68 → %32,18, A sırasında %2,02 → %24,11. Eşiği yeni geçen noktalardaki artışın kaynağı nesnenin hareket ettiği dizideki düzeltme. İkiz taraftan katkı ilk karede sıfır. 27 numaralı renk kartında %68,29 → %67,90. Bu iki sorun çözülmedi. [Ayrıştırma](lab/failures.csv)
- [Önceki 10 dizinin](lab/baseline.csv) aynı tanımlı 2.100 ölçümü, CSV yuvarlaması içinde tekrarlandı. Yeni sınav farklı sahneler kullanıyor. Buradaki düşüş yüzdeleri Cronos'taki görünür izin ne kadar azalacağı anlamına gelmez.

## Işık ve hareket güvenilirliği

Nesnesiz ışık değişimlerinde Bölgesel, iki sıra toplamı 54.000 gözlemin 26.625'inde Sade'nin çıktısını değiştirdi. Kapılı ve Kısa bu sayıyı sıfırladı. Komşu da hiç değiştirmedi. Nesnesiz, tamsayı ve tekdüze kamera kaymasında iki piksel aynı konumu isteyemez. Bu yüzden bu özel durumda sıfır yanlış alarm beklenir.

[Sadece konum saptama stresi](lab/stress.csv), 8 sahnenin 116.708 açılma gözlemi üzerinde yapıldı. Hareket bozulduğunda ağ yeniden çalıştırılmadı.

| Hareket verisi | İşaretlerin doğru payı | Açılmaların yakalanan payı | Açılmayan yerde yanlış alarm |
|---|---:|---:|---:|
| Tam tamsayı | %100 | %100 | %0 |
| Yarı çözünürlük, en yakın | %93,63 | %91,21 | %0,20 |
| Yarı çözünürlük, doğrusal | %88,11 | %81,39 | %0,36 |
| Her bileşene bağımsız ±0,75 piksel | %17,91 | %70,16 | %10,56 |
| Nesnesiz yakınlaştırma | — | — | %1,88 |
| Nesnesiz yakınlaştırma, 32×32 bloklar | — | — | %4,90 |

Sonradan denenen [üç piksel ayrım kontrolü](lab/gap.csv) gürültüde yanlış alarmı %0,10'a indirdi. Buna karşılık 1–2 piksel/kare hareketli nesnelerde 30.219 açılmanın tümünü kaçırdı. Ana kurala alınmadı.

## Kapsam ve doğrulama

- Sekiz yeni, 256×256 SDR, 10 karelik yapay sahne. Her sahnenin nesneli, nesnesiz ve farklı geçmişli eşleri var. İlk üç kare hazırlık. Yedi kare boyunca sabit ve açık kalan 14.178 arka plan noktası izleniyor. Sıralar sahne sayısını iki katına çıkarmıyor.
- İkizlerde t=3'ten itibaren kaynak RGB aynı. İlk açılışta nesnenin hareket vektörü farklı, t=4'ten sonra vektörler de aynı. İkiz farkını yalnızca ağ hafızasına bağlamak doğru olmaz. Eski renk alanı, yumuşatılmış Lab farkının eski nesne rengi yönünde en az 2,3 olduğu pay.
- Büyük CC_SILVER_AARDWOLD ağı CPU üzerinde, Ortak Hızlı, Sade ve Bölgesel birleştirme shader'ları SwiftShader ile çalıştı. 24 dizi × 2 sıra × 9 karede üç yolun ağ girdisi, önceki kare koordinatlarındaki geçmişi, güven ve diğer katkı değerleri aynıydı. Hareketle hizalama ağ tarafında yapıldı. Ekstrapolasyon hesabı CPU uyarlaması.
- [Bağımsız Vulkan tekrarında](lab/vk/all.csv) aynı 24 dizinin iki sırasında tespit, yaş ve üç ekran kuralı için 346.030.080 sayısal değer Python hesabıyla birebir uyuştu. Yarım piksel ve sınır stresi 28.835.840 ek değer, sıfır fark. Bu tekrar Sade ve Bölgesel ekran kayıtlarını okur. Oyunun sunum zincirini çalıştırmaz.
- Güç 2,00. Derinlik ve gelecek kare kullanılmadı. Bu araştırma shader'ı ek çalışma alanı, hareket çakışması için atomik minimum, yaş takibi ve işaretli piksellerde 32 komşu sorgusu içerir. Tek ağ ölçümüyle çalışması, ek GPU maliyeti olmadığı anlamına gelmez.
- RX 9070 XT, Cronos, XeFG, HDR, güç 3,00, gerçek oyun vektörleri, FPS ve gecikme doğrulanmadı. Ürün, gecikme ayarları, menü ve sürüm değişmedi.

[Tüm tablolar](TABLOLAR.md) · [Tekrarlama ve veri sözlüğü](TEKRAR.md) · [Sayısal veriler](veri) · [Önceki Bölgesel araştırması](bol/ONCEKI.md)

## Tekrar denetimi

`python lab/audit.py` sayısal satırları, tabloları, Vulkan sonuçlarını ve hareket stresini karşılaştırır. [Yeniden üretme adımlarının](TEKRAR.md) ardından ek kontroller için `python lab/sensitivity.py`, `python lab/contrast.py` ve `python lab/seed_check.py` çalıştırılabilir. Önceki 10 dizinin özgün JSON kayıtları varsa `python lab/baseline.py` ortak ölçümleri karşılaştırır.

**Sonraki deney.** 26'daki yüksek karşıtlıklı silueti, 27 ve 45'teki doygun renkleri ayrı başarısızlık örnekleri olarak sakla. Oyunda aynı kareye ait kaynak renk, gerçek hareket vektörü ve NR çıktısı ile kask çevresini doğrula. Sadece konum saptama stresine bakarak üç piksel eşiği ekleme. Ölçülmemiş maliyet ve bu kötü örnekler çözülmeden ürünün varsayılanını değiştirme.
