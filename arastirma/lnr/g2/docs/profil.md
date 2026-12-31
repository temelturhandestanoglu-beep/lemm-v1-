# P1 • İnce şekiller ve hareketli parlamalar

Bu bir koruma deneyi. İşlem gerektirmeyen temiz görüntüde adayın şeridi kaydırıp kaydırmadığını, inceltip kalınlaştırdığını veya çevresine hale eklediğini ölçtük. Bağımsız dış görüntü kullanmadık. X ve T aynı analitik tarife dayanır. Ham girdinin hatası tanım gereği sıfırdır. Yöntemler yalnız doğrusal RGB alır. Denetim bilgileri çıkarıma verilmez.

`docs/profil-onkayit.md` bütün renkleri, hareketi, maskeleri ve sınırları içerir. Adaylar bu görüntülerle eğitilmedi. Sonuçlar aday seçimine girmez. Bir analitik aileden 12 şekil ve iki yön elde ettik. Her dizide 35 kare, her karede 12 kesit vardır. Bir yöntemde toplam 10.080 kesit, malzeme başına 1.680 kesit bulunur. Özdeş satırlar bağımsız örnek sayılmaz. 8 bağımsız sahne koşulu sağlanmadığından kalite kararı **BELİRSİZ**.

## Ölçümün anlamı

Düz B ve A görüntülerine verilen yanıtlar, şeridin fon ve tepe düzeylerini tanımlar. Bu kalibrasyon, renk değiştiren bir yöntemin yatayda kaymış gibi görünmesini azaltır. Eşzamanlı kaydedilen RGB hatası, düz ton kayması, kırpma ve kroma farkı da incelenmelidir. Dar şeritlerde %90 parlaklığa veya %50 karşıtlığa hedefin kendisi bile ulaşamayabilir. Bu nedenle gerçek sürekli tarif, örneklenmiş T ve model çıktısı ayrı tutuldu. Ölçülen fark her zaman aynı örnekleme fazında Y eksi T'dir.

Şerit konumu her iki %50 kenarı ve bunların orta noktasıyla izlenir. Genişlik bu kenarlar arasındaki uzaklıktır. Sol ve sağ geçişler %10 ile %90 arasındadır. Kare sırasıyla ölçülen konum ve genişlik hatalarının değişimi, şeridin gerçek hareketi çıkarıldıktan sonraki oynaklıktır. Boyut birimi pikseldir. Dış hale işareti her zaman parlaklık eksenindedir. Koyu bir telde de pozitif değer aydınlanma demektir.

## Karşılaştırma

Her yöntem için 154.704 piksel, 464.112 kanal örneği ve 104.160 dış fon pikseli ölçüldü. %50 düzeyi 9.888 kesitte tanımlı. Toplam 17.088 geçiş tanımlı, her yönde 8.544. Bütün satırlar düz renklerle kalibre edilebildi. İlk üç sayısal sütundaki değerler tüm fazların en büyük mutlak farkıdır. Konum sütununda sol kenar, sağ kenar ve merkez birlikte değerlendirilir. Son sütun düz fon denetimine göre 0,001'i aşan pozitif ve negatif dış hale piksellerini ayrı verir. RGB MAE tüm piksellerdeki ortalamadır.

| Yöntem | Konum | Genişlik | Geçiş | Eksik geçiş | RGB MAE | Dış hale, açık / koyu |
|---|---:|---:|---:|---:|---:|---:|
| Ham | 0 | 0 | 0 | 0 | 0 | 0 / 0 |
| Renk | 0,26161 | 0,52322 | 0,64831 | 0 | 0,068685 | 0 / 0 |
| A1 | 0,18247 | 0,35352 | 0,50167 | 0 | 0,036560 | 7.584 / 3.960 |
| Yeniden eğitilmiş A1 | 0,23900 | 0,46482 | 0,37012 | 0 | 0,038087 | 14.520 / 1.296 |
| S32 | 0,51575 | 0,66755 | 1,33385 | 192 | 0,040108 | 14.124 / 13.380 |
| F | 0,00778 | 0,01434 | 0,04385 | 0 | 0,000152 | 0 / 0 |

Düz renk çıktısı çıkarıldıktan sonra dış bölgede kalan açık ve koyu tepeler S32'de +0,09938 ve −0,10189, F'de +0,00041 ve −0,00039. F'nin konum ve geçiş tepeleri bu deneyde 0,1 piksel altında kalıyor. Zaten temiz girdi üzerindeki küçük değişim, istenen ışık etkisinin üretildiğini göstermez. S32'de 9.888 genişliğin 4.488'i ve iki tarafta ölçülebilen 16.896 geçişin 9.708'i 0,1 pikseli aşıyor. Ardışık 9.408 kesit çiftinde S32'nin en büyük merkez ve genişlik hata değişimleri 0,07614 ve 0,13883 piksel, F'ninkiler 0,00521 ve 0,02145 piksel.

## Malzemeye göre ayrım

Tabloda iki yön ve iki şeklin en kötü mutlak merkez, %50 genişlik, %10–90 geçiş hataları birlikte verilmiştir. Tablonun tamamı piksel cinsindendir.

| Malzeme | S32 merkez | S32 genişlik | S32 geçiş | F merkez | F genişlik | F geçiş |
|---|---:|---:|---:|---:|---:|---:|
| Ten benzeri | 0,22012 | 0,10466 | 1,33385 | 0,00364 | 0,01434 | 0,04385 |
| Saç | 0,09456 | 0,20849 | 0,78040 | 0,00521 | 0,00778 | 0,00813 |
| Kumaş | 0,08292 | 0,19232 | 0,45667 | 0,00109 | 0,00756 | 0,02553 |
| Metal | 0,18530 | 0,66755 | 0,76206 | 0,00272 | <0,00001 | 0,01860 |
| Taş | 0,02604 | 0,39981 | 0,52743 | 0,00094 | 0,00962 | 0,02859 |
| Bitki | 0,01242 | 0,10033 | 0,27542 | <0,00001 | 0,01097 | 0,03314 |

* **Metal.** Sürekli referansta dar ve geniş parlama sırasıyla 4 ve 9 piksel genişlikte. Kenar geçişleri 2 ve 6 piksel. Örneklenmiş dar parlamada geçiş tek başına 0,33333 piksel sapabilir. Bunun üzerine eklenen S32 yatay ortalama genişleme dar parlama için +0,34607, geniş parlama için +0,66097 pikseldir. Geniş parlamada hiçbir aday kırpılmadı. Dar parlamada 42.264 kanal örneğinde renk 6.600, A1 5.304, yeniden eğitilmiş A1 4.680, S32 5.724 kez sınıra ulaştı. Ham ve F sıfır. Yalnız renk işleminin bile kırpma eşliğinde yarı yükseklik ölçüsünü değiştirebildiği görülüyor.
* **Saç.** Karşı ışıklı telde düşey hareket sırasında S32'nin 420 kesitten 96'sı iki tarafta da %90'a ulaşamadı. Bu 192 geçiş hata ortalamasına girmedi. Hiçbir yöntemde %50 aralığı kaybolmadı veya artmadı. Tepe karşıtlığı yarıdan aşağı düşmedi. Bu daha düşük kayıpları dışlamaz.
* **Taş.** Temas gölgesinin düz karanlık örneğinde 576 pikselde ortalama işaretli parlaklık kayması renk için −0,001339, A1 için +0,000251, yeniden eğitilmiş A1 için +0,010640, S32 için +0,000724 ve F için sıfırdır. S32'nin şekil hatası düşük siyah seviyesi kaymasıyla birlikte görüldü.
* **Bitki.** 0,75 piksel uçta örnekleme tek başına merkezi 0,25 piksel kaydırabiliyor. İki yönde toplam 840 kesitin 192'sinde hedefte %50 kesişimi yok. Geriye kalan 648 kesitteki farkları kullanıyoruz. Gözlenemeyen kesitler için korunma iddiası yok.
* **Ten benzeri ve kumaş.** S32'nin en yüksek merkez hatası ve geçiş değişimi koyu dudak sınırı örneğinde oluştu. Kumaşta da en büyük genişlik ve geçiş farkları 0,1 pikseli aştı. Düz şeritler yüz kimliği, dokuma deseninde moiré, optik pürüzlülük, yüzey nemi veya gerçek yaprak davranışı hakkında hüküm vermeye yetmez.

## Tekrar ve kayıt

G2 dizininde gerekli Python ortamıyla çalıştırılır. Her çalıştırmada yeni bir çıkış klasörü seçilir.

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 10 python -m unittest discover -s tests -p test_profile2.py
PYTHONDONTWRITEBYTECODE=1 nice -n 10 python profile2.py .work/profil-yeniden
```

Beş denetim, sabit hedef ve yer değişimi, bulanıklaşma, kaybolma, çiftleme, işaretli hale, kalibrasyon kaybı ve eksik kesişim davranışını sınar. İlk çalıştırmada ölçüm modülü mevcut değildi. Uygulama sonrasında beş test de geçti. Ölçümden önce protokolün SHA-256 özeti doğrulanır.

* `profile2-summary.json` genel tepe ve sayıları saklar. Buradaki `rgb_mae` tek bir şerit ve yöndeki en yüksek ortalamadır.
* `profile2.json.gz` içinde `by_group` her yöntem için malzeme özetlerini, `results` ise her şekil, yön ve yöntem için ham sayısal dökümü verir. Girdi ve ağırlık özetleri de buradadır. `target_sample_error` analitik tariften örnekleme sapmasını tutar. `error` altında `n` ortak destek, `target_n` hedefteki destek, `missing_n` ve `extra_n` farklı tanımlılık durumlarıdır. `per_frame_mean` işaretli, `mae` mutlak ortalamadır. Satır ve kareler sıfırdan sayılır. Ardışık farkta ilk kare indeksi kullanılır. 0,1 eşiğinin yorumu yalnız kenar, merkez, genişlik ve geçişe uygulanır.
* `outside` ve `inside` düz plato renklerine göre sapmayı ölçer. `positive_n` ve `negative_n` sayılarının paydası kendi `n` değeridir. Kırpmanın paydası `rgb.n` kanaldır. `flat_bg` ve `flat_fg` ayrı düz denetimlerin ton sapmalarıdır.
