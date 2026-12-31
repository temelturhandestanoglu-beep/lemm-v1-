# Kayıp kenar, renk ve iki yönlü hale

**Pilot ve C7 bu açık geliştirme denetiminde kaldı.** C7 hareketli ince çizgileri olduğu gibi taşıdı. Ters gri basamakta 18 sütun genişliğinde koyu bant oluşturdu. Aynı kenarın iki yönü ayrı sınanmadığında bu hata görünmüyor.

G2 kökünden çalıştırın. Yeni dosya adı gerekir. `geometry.evaluate.run(model_path)` aynı sözlüğü döndürür. Dosya yazmaz. Komut satırı yalnız sayısal ölçümleri yazar.

```sh
PYTHONPATH=s32/next:s32:. python3 s32/next/geometry/evaluate.py --model s32/next/models/c7.lnr --out .work/c7-sekil.json.gz
PYTHONPATH=s32/next:s32:. python3 s32/next/geometry/isolate.py
PYTHONPATH=s32/next:s32:. python3 -m unittest discover -s s32/next/geometry/tests -v
```

| Ölçüm | Pilot FP32 | Pilot sRGB8 | C7 FP32 | C7 sRGB8 |
|---|---:|---:|---:|---:|
| P1 kayıp geçiş |456|456|0|0|
| P1 en büyük geçiş hatası, px |0,74718|0,90241|0|0|
| Hareketli kayıp kenar |4238|4503|0|0|
| Hareketli fazla kenar |716|1139|0|0|
| Kaybolan şerit |1675|1662|0|0|
| Eski açık tepe |0,103737|0,106146|0,00000002|0,000000013|
| Eski koyu tepe |0,011953|0,009691|0,043646|0,043540|
| Geniş alanda koyu tepe |0,013085|0,012034|0,349169|0,348317|

## Karar ve sınırlar

`pass` yalnız burada tanımlı koruma denetimidir. X=T. Kimlik kontrolü geçti. Aynı sonucun gerçek ışık katkısı, fiziksel renk değişimi veya temiz oyun geometrisi için ayrıca sınanması gerekir. `summary` içinde `fp32` ve `srgb8` ayrıdır. sRGB8 için giriş kodlanıp çözülür, ağ çalışır ve sonuç yeniden kodlanıp çözülür. Kayıp ve konum referansı aynı yuvarlanmış X'tir. `legacy_phase.subpixel` eski sürekli hedefi tanı için ayrıca saklar. Oradaki kodlama hatası tek başına ağ hatası sayılmaz.

* P1, 12 profil ve iki yönde 10.080 kesittir. Konum, kalınlık veya %10–90 geçişte 0,1 pikseli aşmak, gerçek geçişi kaybetmek ve tanımlı yeni bir geçiş eklemek başarısızlıktır. Eski ve yeni hareketli sahnelerde tel, çit, saç, nişangâh, kablo, yaprak, yazı ve eğik çizgi kullanıldı. İki eski ölçekte önceki yöntem ayrıca `old` altındadır. Yeni düşük ve yüksek kontrastlı örneklerde piksel başına 8×8 alt örnek, yön değiştiren yol ve 1/8 px ilerleme vardır.
* `ordered` bütün hareketli çeşitleri kapsar. FP32'de 75.022 ve sRGB8'de 74.830 hedef kenar bulunur. Renk eksenindeki %50 kesişimleri aynı yönde ve aynı sırada, en fazla iki piksel uzakta eşleşir. Dinamik program önce eşleşme sayısını artırır, aynı sayıda toplam yer değişimini azaltır. Daha uzaktaki bir kenar iki ayrı sayaçta görünür. Hedef kayıp, aday fazladır. Kayıp değer boş kaldığında hata sıfır olmaz. Şerit genişliği ardışık, zıt yönlü eşleşmelerden hesaplanır. Arada yeni geçiş varsa bölünme sayılır. %10 ve %90 aynı yarı seviye kenarına ait olmalıdır. Hedefte tanımsız ince geçişler ölçülebilir orta çizgi ve şerit denetiminde kalır.
* Hareketli düzeltme Y−X parlaklığı aday ve hedefin aynı ekseninde doğrusal örneklenir. `flicker` hizalanmış ardışık farktır. `return_error` aynı konuma geri gelme hatasıdır. Sürekli alt piksel değişimi ve tamsayı eşliği ayrı kalır. 16 tamsayı konumu ve tam dönemin üç ek kayması, 88×72 ve 103×79 boyutları, 31 px çevreli karo birleşimleri ve iç alan eşliği kontrol edilir. Dış sınırın dolgudan kaynaklanan farkı ayrı kaydedilir.
* Eski 18 basamakta G32'nin dondurulmuş açık ve koyu tepe karşılaştırmaları 0,022886395 ve 0,001772583'tür. Geniş denetimde 128×128 sahnede her yanda önce 32 px ötesindeki ortalama RGB değişimi çıkarılır. İşaretler ve yansıtılan karşı renk ayrılır. `a` ilk plato, `b` ikinci platodur. Eşdeğer uzunluk bant piksel sayısı / 32, genişlik 0,001'i aşan piksel sayısı / uzunluktur. Enerji kareler toplamıdır. Bu ekranda gri kimlik için yeni siyah veya beyaz sıfır, kanal aralığı ve hata en çok 0,001'dir. Renk paleti ve parlak noktalarda kanal, ton, kromatik açı, doygunluk ve kırpma sayıları ek tanıdır.
* Ham satırlar `p1`, `moving`, `transfers`, `grey` ve `palette` altındadır. Yakın kareleri bağımsız saymamak için aile istatistikleri her ailede ölçülebilen dört çeşit ortalaması üzerinden tohum 2027 ile 4.000 çekim kullanır. Geçişi tanımsız bir çeşidi olan ailede ilgili ortalama boş kalır. Eksikler ve en kötü ölçüler kabul denetiminde korunur. Bütün sonuçlar sentetiktir.

## C7 ayrıştırması

`evidence/c7-dark.json` aynı ağırlıklarla birer özelliği bellekte sıfırlama denemesidir. Açık soldan koyu sağa inen gri basamakta `confidence` ve `dip` sıfırdır. `dark` 0,28 ve katsayısı −1,247033 olduğundan 2.304 pikselde yaklaşık −0,349169 artık oluşur. Yalnız `dip` çıkarıldığında kalır. Yalnız `dark` çıkarıldığında kaybolur. Düzeltme son renk kırpmasından önce oluşur. Gri geçiş hatası 17,80 px'e ulaşır. Ters koyu basamakta 112 satırın her birinde orta geçiş ±2 px eşleme aralığının dışına çıkar. İleri ve ters renk sızıntısı sayaçları bağımsızdır. Bu ayrıştırma özelliği kaldırmanın gerçek gölge hedefinde kabul edileceğini göstermez.

İlk eşleme testinde dinamik programın son hücresi bir indis fazla okunuyordu. Sıra ve bölünme testleri bunu yakaladı. İndis düzeltildi. 24 px çevreli ilk pilot denemesinin ardından yeni model için gereken çevre 31 px'e çıkarıldı. İki aday ve kimlik kontrolü aynı son tanımda tekrar çalıştırıldı.
