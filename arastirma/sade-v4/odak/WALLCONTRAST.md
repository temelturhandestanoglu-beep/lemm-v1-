# Duvar taşıması · Plum üzerinde dört karşılaştırma

**Dört Plum seçeneği arasında tam taşıma sekiz koşulun hepsinde en düşük ortalama izi ve renk hatasını verdi. Duvar koşulunun açıldığı adımda ise her koşulda özgün Plum’dan daha büyük zamansal hata üretti.** Düz 30’da tam taşıma zamansal RMS’yi de düşürdü. Düz 60’ta iki ağda da dört seçeneğin tamamı V3’ten daha fazla dalgalandı. Tek faza taşıma sekiz karşılaştırmada da Plum’ın zamansal RMS’sini artırdı. Alt düz 60’ta dört seçenek de iz ve renk hatasında hem V3 hem Aspen’in gerisinde kaldı.

[Ön kayıt](WALLCONTRAST-PLAN.md) doğrultusunda yalnız Plum’ın iki son duvar taşıma işlemini değiştirdik. **Plum** iki geçişi birlikte ve en çok yarım ağırlıkla taşır. **Plain** bu son adımı atlar. Önceki duvar düzeltmesi çalışmaya devam eder. **Full** aynı koşulda düzeltme öncesi P₀, Q₀ çiftini tam olarak geri alır. **Phase** yalnız o karede yenilenen katkıyı geri alır. Yuva 0’da P, P₀ olur ve Q’ya P₀ − P eklenir. Yuva 1’de P sabitken Q’ya (Q₀ − Q) − (P₀ − P) eklenir. Q çıkışı kırpılabilir. Ağın ham katkılarına ancak yaklaşık olarak karşılık gelen bu farklar son görüntüde doğrusal davranmak zorunda değildir.

## Eşli ölçüm

[Orchard yüzey çalışmasının](ORCHARDSURFACE.md) iki ağı ve aynı sahneleri kullanıldı. Düz 30 ve dokulu 30 için koşul başına 11.172, düz 60 için 4.746, ışık için 77.044 merkez var. Hareketli elips çekildikten sonraki altı açık yaş ve ışıkta girişler eşitlendikten sonraki altı yaş ölçüldü. V3 ve Aspen denetimleri önceki koşudan alındı.

Her yöntemin işaretli RGB8 hatası olaylı görüntü eksi kendi olaysız eşidir. **İz** altı yaştaki mutlak kanal hatalarının ortalaması, **zamansal RMS** bu hataların işaretli değerlerindeki beş ardışık değişimin kare ortalamasının karekökü. İlk açık yaştan önceki adım hesaba girmez. Küçük değer daha iyi.

### İz / zamansal RMS · RGB8 kodu

| Ağ ve koşul | V3 | Aspen | Plum | Plain | Full | Phase |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,05399 / 0,20930 | 0,05148 / 0,18822 | 0,09478 / 0,26073 | 0,02190 / 0,15683 | 0,04895 / 0,21783 |
| base düz 60 | 0,15399 / 0,13852 | 0,04455 / 0,19547 | 0,06637 / 0,16567 | 0,08338 / 0,16686 | 0,03882 / 0,17762 | 0,06463 / 0,21307 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,49317 / 0,58544 | 0,47750 / 0,58204 | 0,64872 / 0,57911 | 0,28673 / 0,67357 | 0,47074 / 0,58958 |
| base ışık | 0,91545 / 1,33713 | 0,43197 / 0,90838 | 0,40006 / 0,87965 | 0,52557 / 0,85085 | 0,26263 / 0,95843 | 0,39447 / 0,88363 |
| alt düz 30 | 0,07636 / 0,25309 | 0,06805 / 0,18882 | 0,08593 / 0,24004 | 0,11963 / 0,29346 | 0,04508 / 0,21606 | 0,07571 / 0,29800 |
| alt düz 60 | 0,05667 / 0,20415 | 0,05007 / 0,16190 | 0,12007 / 0,25880 | 0,17225 / 0,30751 | 0,07986 / 0,26235 | 0,11002 / 0,33673 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,40306 / 0,60156 | 0,40499 / 0,60140 | 0,54778 / 0,60761 | 0,25344 / 0,65859 | 0,41397 / 0,69211 |
| alt ışık | 0,68943 / 1,08839 | 0,31104 / 0,72326 | 0,29937 / 0,70002 | 0,39799 / 0,69414 | 0,19175 / 0,73038 | 0,31003 / 0,73153 |

### Renk hatası · RGB8 kodu

İşaretli hatanın R−G ve B−G bileşenlerinin tüm yaş ve merkezlerdeki RMS’si.

| Ağ ve koşul | V3 | Aspen | Plum | Plain | Full | Phase |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,43177 | 0,31148 | 0,30817 | 0,39244 | 0,20473 | 0,30158 |
| base düz 60 | 0,48119 | 0,27075 | 0,34457 | 0,37980 | 0,26419 | 0,34076 |
| base dokulu 30 | 0,82776 | 0,69257 | 0,67880 | 0,70701 | 0,51841 | 0,67893 |
| base ışık | 1,53725 | 0,84723 | 0,76536 | 0,78983 | 0,66827 | 0,76513 |
| alt düz 30 | 0,36910 | 0,35116 | 0,35641 | 0,42139 | 0,25641 | 0,33419 |
| alt düz 60 | 0,31424 | 0,33143 | 0,42322 | 0,50734 | 0,34468 | 0,40503 |
| alt dokulu 30 | 1,11362 | 0,93131 | 0,88419 | 0,92997 | 0,77083 | 0,88496 |
| alt ışık | 1,86960 | 1,04029 | 0,93025 | 0,96649 | 0,84973 | 0,93160 |

## Değişim hangi adımda oluştu?

Tabloda her hücredeki dört sayı **00 / 01 / 10 / 11** sırasıyla duvar koşulu iki yaşta da kapalı, açılıyor, kapanıyor ve iki yaşta da açık durumlarına aittir. Önceki üç durumlu Orchard kaydında 2 duvarı gösteriyordu. Burada yalnız duvar açıkken 1 kullanıldı. Önceki 0 ve 1 birlikte 0 sayıldı. Düz ve dokulu koşullarda 10 örneği yok. Işıkta ağ başına 20.514 kapanış var.

Değerler, başlıkta belirtilen fark yönünde **zamansal kare hata toplamındaki değişim**. Artı kayıp, eksi kazanç, birim kod². Bir satırda dört terimin toplamı ilgili iki RMS karesinin farkının 15 × merkez sayısıyla çarpımına eşittir. Satırlar farklı sayıda merkez içerir.

| Ağ ve koşul | Plum − V3 | Plum − Plain | Full − Plum | Phase − Plum |
|---|---:|---:|---:|---:|
| base düz 30 | +621 / +432 / 0 / −1.428 | 0 / −1.314 / 0 / −4.141 | 0 / +1.658 / 0 / −3.473 | 0 / +397 / 0 / +1.618 |
| base düz 60 | +253 / +380 / 0 / −45 | 0 / +396 / 0 / −424 | 0 / +937 / 0 / −645 | 0 / +162 / 0 / +1.116 |
| base dokulu 30 | +1.225 / +10.903 / 0 / −17.673 | 0 / +9.742 / 0 / −9.173 | 0 / +28.450 / 0 / −9.190 | 0 / +1.600 / 0 / −120 |
| base ışık | −268.392 / −767.531 / −6.845 / −129.225 | 0 / +116.043 / −1.669 / −56.779 | 0 / +232.147 / −1.533 / −63.257 | 0 / +10.202 / −80 / −2.009 |
| alt düz 30 | +1.624 / −2.781 / 0 / +79 | 0 / −697 / 0 / −4.079 | 0 / +2.714 / 0 / −4.547 | 0 / +1.151 / 0 / +4.075 |
| alt düz 60 | +585 / +324 / 0 / +892 | 0 / −231 / 0 / −1.733 | 0 / +1.861 / 0 / −1.729 | 0 / +867 / 0 / +2.437 |
| alt dokulu 30 | −173 / +4.047 / 0 / −15.606 | 0 / +4.528 / 0 / −5.786 | 0 / +17.343 / 0 / −5.268 | 0 / +3.176 / 0 / +16.486 |
| alt ışık | −12.905 / −670.200 / −5.261 / −114.312 | 0 / +45.529 / −1.376 / −34.681 | 0 / +91.998 / −1.198 / −40.606 | 0 / −22.864 / +160 / +74.840 |

- **Düz 30.** Full, Plum’a göre duvarın açıldığı adımda base için 1.658, alt için 2.714 kod² ekledi. Duvar açık kalırken sırasıyla 3.473 ve 4.547 kod² kazandı. Düz 60’ta açık kalan adımlardaki kazanç iki ağda da açılış kaybını karşılamadı.
- **Düz 60.** Plum ile V3 arasındaki fark base için +588, alt için +1.801 kod². Bunun 253 ve 585 kod²’lik bölümleri duvar iki yaşta da kapalıyken geldi. Dört seçeneğin bu kesitteki RGB8 değerleri aynı. Geçerli geçmişteki son taşıma tek başına bu farkı gideremiyor.
- **Dokulu 30.** Full, Plum’a göre iz ve renk hatasını düşürse de açılıştaki ek 28.450 ve 17.343 kod² yüzünden iki ağda da zamansal RMS V3’ü aştı.
- **Işık.** Plain en düşük zamansal RMS’yi verdi. Full ile Plum farkında açılış tek başına base için +232.147, alt için +91.998 kod². Buna karşılık altı yaştaki ortalama iz Full’da daha düşük. Hatanın sıfıra daha hızlı inmesi de zamansal RMS’yi büyütebilir. Full’da ışığın beş ardışık değişiminde sıfırdan uzaklaşma toplamı iki ağda da sıfır.

### Sonraki yaşın yuvasına göre fark

Her hücrede **yuva 0 / yuva 1** için ayrı zamansal kare hata farkı var. Yuva, sonraki karenin fazı. Örneğin ışıkta eşitlenme sonrası ilk geçiş her zaman yuva 1’e gelir. Satırlar yuvaların etkisini zamandan bağımsız olarak ölçmez.

| Ağ ve koşul | Plum − Plain | Full − Plum | Phase − Plum |
|---|---:|---:|---:|
| base düz 30 | −2.011 / −3.444 | −255 / −1.560 | +2.404 / −389 |
| base düz 60 | +14 / −42 | −91 / +383 | +1.007 / +271 |
| base dokulu 30 | +1.405 / −836 | +9.722 / +9.538 | +1.951 / −471 |
| base ışık | −36.107 / +93.702 | −41.712 / +209.069 | −137 / +8.250 |
| alt düz 30 | −2.345 / −2.431 | −553 / −1.280 | +4.397 / +829 |
| alt düz 60 | −1.117 / −847 | +289 / −157 | +2.816 / +488 |
| alt dokulu 30 | +1.422 / −2.680 | +8.873 / +3.202 | +14.857 / +4.805 |
| alt ışık | −19.437 / +28.909 | −22.246 / +72.440 | +62.557 / −10.421 |

## En kötü yerel artışlar

Her sütunda V3’e göre **tek piksel / 5 × 5 pencere** için en büyük ek zamansal kare hata var. Birim kod². Her pencerenin 25 noktası aynı yaş ve kareyi paylaşır. Her yöntem için en kötü yer ayrı aranır.

| Ağ ve koşul | Plum | Plain | Full | Phase |
|---|---:|---:|---:|---:|
| base düz 30 | 3 / 42 | 3 / 50 | 3 / 42 | 3 / 50 |
| base düz 60 | 2 / 25 | 2 / 25 | 2 / 25 | 2 / 25 |
| base dokulu 30 | 48 / 175 | 48 / 116 | 121 / 406 | 48 / 196 |
| base ışık | 65 / 165 | 30 / 61 | 283 / 708 | 100 / 223 |
| alt düz 30 | 4 / 44 | 4 / 44 | 4 / 44 | 4 / 44 |
| alt düz 60 | 3 / 30 | 3 / 30 | 3 / 35 | 3 / 35 |
| alt dokulu 30 | 28 / 158 | 23 / 104 | 96 / 553 | 37 / 265 |
| alt ışık | 49 / 534 | 49 / 534 | 64 / 534 | 49 / 534 |

Aynı merkez ve zamanda karşılaştırıldığında base düz 30’da (96, 92), kare 5 ve yaş 2’de pencerenin iki ardışık yaşında da duvar kapalı. Dört seçenekte de 47, V3’te 5 kod² ölçüldü. Alt düz 60’ta (66, 70), kare 5 ve yaş 2’de de duvar kapalı. Dört seçenek 30, V3 sıfır kod² verdi.

Base ışıkta (156, 185), kare 7 ve yaş 2’de 25 pikselin tümünde duvar koşulu açıldı. O pencerede V3 1.079, Aspen 730, Plum 847, Plain 550, Full 1.737 ve Phase 1.025 kod² verdi. Full − Plum farkı +890 kod². Alt ışıkta (371, 199) merkezindeki +534 kod² tepe ise duvar iki yaşta da kapalıyken dört seçenekte ortak.

## Kapsam ve tekrar

Yerel Mesa 25.2.8 ile llvmpipe LLVM 20.1.2 üzerinde 384 × 216 çözünürlük, 3,00 güç ve 2 ağ × 4 koşul × 2 eş × 12 kare × 4 yol kullanıldı. **768 yeni yazılımsal Vulkan karesi** CI toplamına eklenmedi. Bunlar bilinen koşullarda neden araştırmasıdır. Gerçek oyun performansı, süre veya yeni bir adayın bağımsız başarısı ölçülmedi.

- [Yakalama](wallcapture.py) iki ağın programlarını ve Plum’ın iki derlenmiş sürümünü eski kayıtla eşleştirdi. [Analiz](wallcontrast.py), kaynak ve çıktı SHA-256 değerlerini, yeni çalıştırıcının kaynağını ve dört gölgelendiricinin tanımlı dönüşümden geldiğini denetledi. Eski Plum’ın seçilmiş 7.497.648 RGB8 baytının tamamı yeni yakalamayla aynı.
- Eski gözlem kopyasındaki ortak duvar işareti kullanıldı. Bu işaret taşıma koşulunu bildirir. Etkin 764.296 piksel-yaş örneğinde Plum’a göre Plain 278.912, Full 285.021, Phase 100.256 RGB üçlüsünü değiştirdi. Seçili olaysız eşlerde ve olaylı eşin duvar dışındaki noktalarında üçü de sıfır kanal değiştirdi.
- Eski kayıt sırası V3, Aspen, Olive, Cherry, Plum, Quince, gözlem. Yeni sıra Plum, Plain, Full, Phase. Her ağda düz 30, ışık, düz 60, dokulu 30 sırası korunur. Her blokta yöntem, eş, altı yaş, merkez ve RGB eksenleri var. İki boyutlu koordinatlar ve kareler sıfırdan, yaş birden başlar.
- Ağ başına 48 yeni AAGE, AROW, RROW satırı var. Eski AROW fark alanları V3’e, yenileri Plum’a göre. Plum için karşılaştırmanın başlangıcına bağlı beş alanın sıfır oluşu, diğer alanların eski değerlerle eşliği denetlendi. Önceki V3, Aspen ve Plum toplamları, geçişleri ve Plum karşılaştırmalarındaki tepe konumları ayrıca doğrulandı.
- [Ham toplamlar ve tanıklar](evidence/wallcontrast.json) içinde `contrasts` sağ yöntem eksi sol yöntemdir. `positive` ve `negative` önce piksel başına kayıp ve kazancı ayrı toplar. `worst_step` zamansal, `worst` mutlak, `worst_chroma` renk artışlarını gösterir. `spots` en kötü tek piksel koordinatlarındaki altı işaretli hatayı verir. `capture.files` yeni ikili verinin ve günlüğün, [önceki kayıttaki](evidence/surface_orchard.json) aynı alan eski girdilerin SHA-256 değerlerini içerir.

Kayıt testleri geçici ham dosyalar olmadan Odak dizininde çalışır.

```bash
taskset -c 1 python3 -B -m unittest test_wallcapture test_wallcontrast
```

Tam tekrar için [önceki çalışmadan](ORCHARDSURFACE.md) kalan `latest` dizinini ve aynı araç zincirini kullanın. Yeni dizin önceden var olmamalı. Son komut kendi ölçüm kaydını yeniden üretir.

```bash
set -euo pipefail
fresh=$(mktemp -d)
taskset -c 1 python3 -B wallcapture.py "$latest" "$fresh/wall"
taskset -c 1 python3 -B wallcontrast.py "$latest" "$fresh/wall"
```
