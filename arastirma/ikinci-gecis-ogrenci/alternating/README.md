# Dönüşümlü geçiş ve iki yönlü eksik katkı tahmini

**Güncel çalışma** · [Sade ekran rengi ve hızlı ışık](RENK.md) · [18 dizi](RENK-TABLOLAR.md) · [Deney kodu](sade_renk.py) · [İşlem sırası](RENK-YONTEM.md)

**Önceki çalışma** · [Sade ve yüzey yaşı deneyi](SADE.md) · [1–12 yaş](SADE-YAS.md) · [18 dizi ve eşlenmiş iz](SADE-SINAV.md)

**Önceki çalışma** · [Girdi, piksel türü ve geçmiş deneyi](GIRDI.md) · [Tüm tablolar](GIRDI-TABLOLAR.md) · [Tekrar ve ölçü tanımları](GIRDI-YONTEM.md)

Aşağıdaki ilk çalışma tarihsel kayıt olarak korunuyor. Yeni deneyde 486 parametreli model kullanılmadı.

22 Aralık 2026 · [Test öncesi sabitleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5b29491d7f5889dd942c5e3e62137340854d51c7) · [Yalnız NumPy kullanan tahminci](tahmin.py) · [Tekrarlama ve puanlama](TEKRAR.md)

**Karar**  
Bu ağı iki yönde otomatik devreye almayı önermiyorum. Yüzey ilk açıldığında A ölçülmüşse tahmin edilen B ekran hatasını ortalamada %28 düşürdü. B ölçülmüşse tahmin edilen A hatayı yaklaşık %80 artırdı. 2–6. karelerde taşıma daha iyi. Sabitlenen ağ ve başarısız denemeler karşılaştırma için korunuyor. Ürün değişmedi.

## Bağımsız kontrol

Aynı karede iki ağı birden çağırmayan yolu şu şekilde uyguladık.

- Çift karede A = N(x) − x. Tek karede giriş = clip(x + taşınmış A), B = N(giriş) − giriş. Ekran, x ile mevcut ölçüm ve önceki kareden taşınan diğer katkının toplamıdır.
- A ve B kendi iki kare önceki ham ağ çıktısını kullanır. Görüntüye eklenen tahmin, bir sonraki ölçümün parçası olmaz. Her yöntem akışında kare başına bir NR çağrısı vardır. Karşılaştırma referanslarının ek çağrıları yalnız deney içindir.
- Özgün büyük Silver FP8 ağı, otomatik maske açık, CPU yaklaşımı. 256×256 boyutunda on yapay hareket dizisi, dizi başına üç ısınma ve yedi ölçüm karesi. Öğretmen ağırlıkları, kareler ve özel günlükler depoya eklenmedi. Witcher 3, World at War, satranç, uzay istasyonu ve karlı dağ hiçbir aşamada yer almadı.

**42,05 dB bu deneyde tekrarlanmadı.** İlk ölçümdeki 10 dizinin üreticisi ve birebir puanlama koşulları bu çalışmada mevcut değildi. Bu sonuç ayrı bir veri kümesine aittir.

| Tüm kare kontrolü, 70 kare | Sonuç |
|---|---:|
| Ham taşıma ve aynı tohumlu Gerçek 2, bütün pikseller birlikte | 32,20 dB |
| Aynı karşılaştırma, kare başına dB ortalaması | 34,07 dB |
| Ham taşımanın iki ayrı referansa çapraz hatası | 33,90 kod² |
| Aynı çapraz hatanın dB karşılığı | 32,83 dB |
| R1 ile R2 arasındaki PSNR | 39,00 dB |

R1 ve R2, yöntemin kullandığı tohumlardan ayrı iki Gerçek 2 tekrarıdır. Aşağıdaki ana puan **ortalama((M − R1) × (M − R2))**, 0–255 ölçeğinde kanal başına kod². Küçük daha iyi. Bu işlem referansların birbirinden bağımsız rastgele bölümünü beklenen değerde ayırır. Yöntemin kendi rastgeleliği kalabilir. R1 ile R2 arasındaki fark üst sınır oluşturmaz.

| Alan | Karelerdeki payı | Ham taşımanın toplam çapraz hatasındaki payı |
|---|---:|---:|
| Yeni açılan yüzey | %4,93 | %19,99 |
| Ani ışık değişimi | %1,08 | %6,98 |
| İki olayın ilk karesi | %6,02 | %26,98 |
| Sonraki 2–6. kareler | %13,96 | %15,85 |
| İlk 1–6 kare birlikte | %19,98 | %42,83 |

İlk karede hata yoğunluğu alan payının yaklaşık 4,5 katı. Bu çalışmadaki maske geometrik görünürlüğe ve kaynak ışığındaki değişime dayanır. Önceki deneyde bildirilen %8 alan ve yarıdan fazla hata oranı burada aynı çıkmadı.

## Yalnız işaretli bölgeler

İlk iki satır tek yönlü kontrol için her karede P1 çalıştırır. Tek karede B ölçen birleştirici aynı anda o karenin gerçek P1'ine erişemez. Bu nedenle aynı ölçümü kullanan iki ayrı kontrolü de verdik. B üzerinden Ekstrapolasyon, `clip(x + B)` ile kurulan deneysel bir kontroldür.

| Yöntem | Açılma anı | Işık değişimi | İkisi ilk kare | 2–6 | 1–6 | 1–6 dB ↑ |
|---|---:|---:|---:|---:|---:|---:|
| Her kare P1, düz iki kat | 47,37 | 510,89 | 130,65 | 56,53 | 78,85 | 29,16 |
| Her kare P1, Ekstrapolasyon | 65,45 | 199,93 | 89,61 | 60,89 | 69,54 | 29,71 |
| Her kare P1, ek işlem yok | 128,01 | 116,22 | 125,89 | 109,79 | 114,64 | 27,54 |
| Ham taşıma | 137,35 | 219,06 | 152,03 | 38,49 | 72,68 | 29,52 |
| Ölçülen A veya B'yi ikiye katla | 109,71 | 893,13 | 250,47 | 91,93 | 139,67 | 26,68 |
| Ölçülen A veya B ile Ekstrapolasyon | 97,91 | 424,15 | 156,53 | 91,60 | 111,15 | 27,67 |
| Geçiş başına bir katsayı | 122,48 | 259,92 | 147,18 | 112,81 | 123,16 | 27,23 |
| Doğrudan 12 | 191,63 | 503,93 | 247,74 | 132,85 | 167,45 | 25,89 |
| Ortak kayıp 12 | 184,59 | 359,35 | 215,99 | 163,46 | 179,28 | 25,60 |
| **Sabitlenen ortak kayıp 24** | **185,91** | **366,67** | **218,39** | **150,72** | **171,10** | **25,80** |
| Yalnız ekran kaybı 12 | 166,79 | 205,02 | 173,66 | 167,76 | 169,54 | 25,84 |

Eğitimde sekiz hareketli diziden 718.396, seçimde iki ayrı diziden 197.534 piksel-kare vardı. Bunlar durağan görüntü çiftleri değildi. Her iki yönden gelen örnekler 1–6 yaş aralığındaydı. Seçilen modelde kayıp %60 gerçek eksik katkı, %40 ekrandaki toplam sonuç üzerinden hesaplanır. 24 sayısı her yönün gizli katman genişliğidir. [Seçim kuralı](PROTOKOL.md) ve [tüm doğrulama sonuçları](freeze.json) testten önce sabitlendi. Yeniden çalıştırmada aday ağırlıkları, tahmin dosyası ve eğitim kaydı bayt düzeyinde eşleşti.

**Neden ortalama kötüleşti?** Açılma anında 10 dizinin 7'sinde ekran hatası düştü. En büyük kayıp renk paleti dizisinde 202,11'den 802,51'e çıktı. Bu tek diziyi çıkarıp başarı puanı üretmedik. Gerçek oyun geneli hakkında bir kazanma oranı çıkarılamaz.

## A ve B yönlerinin ayrılması

| Olay | Ölçülen | Taşınan eksik katkı hatası | Öğrenilen eksik katkı hatası | Ekran, taşıma → tahmin |
|---|---|---:|---:|---:|
| Açılma | A | 117,38 | 79,57 | 131,71 → 94,72 |
| Açılma | B | 129,53 | 161,00 | 141,58 → 254,41 |
| Hızlı ışık | A | 180,06 | 118,59 | 172,48 → 144,12 |
| Hızlı ışık | B | 1.116,29 | 258,30 | 242,57 → 478,98 |
| 2–6 | A | 44,23 | 68,71 | 48,44 → 71,08 |
| 2–6 | B | 10,57 | 192,60 | 29,50 → 222,62 |

B hesaplanırken girişte zaten taşınmış A vardır. Yanlış A, B'yi de değiştirir. Örneğin hızlı ışık değişiminde B ölçülen karelerde A'yı tahmin etme hatası %77 düştüğü halde ekran hatası neredeyse ikiye katlandı. Eski A ile yanlış girdiden alınan B'nin hataları bazı piksellerde birbirini kısmen götürüyordu. B sabit tutulup gerçek A sonradan eklendiğinde bile bu grupta 561,43 kod² hata kaldı. A/B gruplarındaki ışık olaylarının zamanları farklı olduğu için farkın tamamını geçiş sırasına bağlamıyoruz.

Renk paletinin ilk puanlanan karesindeki 4.163 olay pikselinde kırmızı kanalı örnek alalım. Ölçülen B +25,04, referansların ortalamasında gerçek A +0,16. Bu B ile ekranı referansa getiren eksik terim −33,31 iken model +37,31 önerdi. [Bileşen ayrımı](decomposition.json) bu çelişkiyi gösteriyor.

Sinyali bir kodu aşmayan grupta 1–6 kare hatası 34,34'ten 39,23'e çıktı. Daha güçlü sinyallerde 73,41'den 173,63'e çıktı. [Zayıf sinyal kontrolü](weak.json) ve bileşen ayrımı sonradan yapılan tanı kontrolleridir. Modele yeni bir eşik veya düzeltme eklenmedi.

## Renk, ayrıntı, iz ve tek/çift kare

Tüm ölçüler kod², düşük daha iyi. Renk için R−G ile B−G artıklarını, ayrıntı için komşu farklarını ölçtük. Renk, ortalama RGB sapması ve ayrıntı sütunları 1–6. karelerdeki işaretli pikselleri kullanır. İz sütunu, nesneli ve nesnesiz eşleştirilmiş üç dizinin ilk açılma anındaki cevap farkıdır. Titreme sütunu aynı arka plan pikselinin birbirini izleyen üç karedeki yüksek frekanslı hatasını ölçer. İz ve titreme ölçüleri insan algısıyla birebir eşlenemez.

| Yöntem | Renk | Kare ortalaması | Ayrıntı | İz | Titreme |
|---|---:|---:|---:|---:|---:|
| Gerçek 1 | 126,18 | 49,19 | 4,40 | 108,74 | 0,57 |
| P1 ile düz iki kat | 77,01 | 19,77 | 4,82 | 65,39 | 1,05 |
| P1 ile Ekstrapolasyon | 65,56 | 29,66 | 4,16 | 68,77 | 0,86 |
| Ham taşıma | 67,25 | 23,16 | 8,18 | 115,47 | 9,24 |
| Ölçülen farkı ikiye katla | 130,33 | 32,51 | 9,56 | 91,33 | 53,61 |
| Ölçülen farkla Ekstrapolasyon | 81,76 | 32,61 | 7,41 | 79,96 | 37,90 |
| İki katsayı | 105,06 | 42,96 | 6,79 | 95,30 | 20,54 |
| Doğrudan 12 | 238,94 | 73,18 | 7,71 | 89,63 | 61,14 |
| Ortak 12 | 228,87 | 72,68 | 7,63 | 97,19 | 68,46 |
| Sabitlenen ortak 24 | 246,18 | 69,32 | 7,57 | 86,56 | 70,78 |
| Yalnız ekran 12 | 182,32 | 69,24 | 8,58 | 86,31 | 46,72 |

İz için işaretli anlarda 57.337 piksel-kare eşleştirildi. O an açılan pikseldeki kaynak rengi iki tekrarda aynı. Nesne çevrede görünmeye devam ettiğinden genel ton veya bağlam da fark yaratabilir. Sabitlenen model 1–6 grubunda ayrıntı hatasını taşımaya göre biraz azalttı, fakat renk hatası ve titreme arttı. İki fazın aynı giriş ve tohumlarla yer değiştirdiği [ek kontrolde](phase.json) faz farkının yarısının karesi 17,97'den 72,75'e çıktı.

## Maliyet

Her karede bir Silver çağrısı. İki yönlü model toplam 486 parametre taşır ve bir pikselde tek yön çalışır. 6 → 24 → 3 ağında seçilen piksel başına 216 çarp-topla var. Yalnız ilk olay bölgesinde ortalama 13,0, 1–6 bölgesinde 43,2 çarp-topla/tam kare pikseli eder. Maske çıkarma, bellek erişimi, hareketle taşıma, ReLU ve sınırlama buna dahil değil.

NumPy, CPU, 256×256, tek BLAS iş parçacığı, 70 kare. Karede her aşama bir kez ısıtıldıktan sonra üç tekrarın ortancası alındı. Aşağıdaki değerler bu 70 ortancanın medyanı ve yüzde 95 noktası. Her iki sütun ms cinsinden. Taşıma girdisinin zaten hizalanmış olduğu varsayılıyor. Ağ, hareket kestirimi, ışık ve görünürlük maskesi üretimi dahil değildir.

| İş | Medyan ms | P95 ms |
|---|---:|---:|
| Taşınan farkı toplama ve kırpma | 0,10 | 0,16 |
| Yalnız ilk olay, seçili dizi hazır | 0,23 | 0,32 |
| İlk olay, seçim ve birleştirme dahil | 1,09 | 1,37 |
| 1–6, seçili dizi hazır | 0,73 | 1,32 |
| 1–6, seçim ve birleştirme dahil | 2,28 | 3,58 |
| Tam kare düz iki kat | 0,07 | 0,10 |
| Tam kare Ekstrapolasyon | 22,46 | 31,24 |

Gerçek RX 9070 XT süresi, oyun FPS'i, GPU bellek maliyeti, HDR, gerçek hareket vektörü hataları ve hızlandırılmış model doğrulanmadı. 48 otomatik kontrol geçti. Öğretmen CPU'da özgün büyük FP8 ağırlıklarını yaklaşık işler.

## Claude için sonuç

`from tahmin import tahmin` ile tek dosya kullanılabilir. `tahmin(x, olculen, 1)` B'yi, `tahmin(x, olculen, 2)` A'yı verir. İki çıkış da işaretli RGB farkıdır. [Örnek çağrı](TEKRAR.md) ve [ayrıntılı sonuçlar](results.json) depoda.

A ölçülmüşken açılma anında B'yi kestirmek araştırmaya değer. B ölçülmüşken, ölçümün hangi taşınan A ile alındığı önem kazanıyor. Bir sonraki bağımsız deneyde B çağrısından **önce** açılan bölgede giriş A'sının güvenilirliğini sınamak, B'den sonra yalnız eksik A'yı düzeltmekten daha açıklayıcı olabilir. Bu önerinin etkisi ölçülmedi.

[CPU ham özeti](cpu.json) · [Adayların ağırlıkları](models.json) · [Testten önce sabitlenen yöntem](PROTOKOL.md)
