# Erken ve geç duvar düzeltmesi · İki katkının ortak hesabı

**Balance, base ağın dokulu zemininde ortalama izi 0,47750’den 0,13424’e düşürdü. Aynı görüntüde en kötü 5 × 5 renk hatası artışı 109’dan 1.347 kod²’ye çıktı.** Alt ağda dokunun zamansal RMS’si üç denemede de V3’ten yüksek. Düz 60’ta iki ağda da üç yöntem V3 ve Plum’dan fazla dalgalandı. Kazançlar ve kayıplar her yöntem için ayrı değerlendirildi.

## Ne değişti?

[Ön kayıt](CENTERLINE-PLAN.md) ile üç işlem tanımlandı. Her biri 3,00 gücünde, grup içinde, boşluk sıfır ve `g_new` pozitifken iki alt koşulda çalışır. **Erken** koşulda geçmiş geçersiz. **Geç** koşulda geçmiş geçerli, hız 0,25 pikselin altında ve `v4_change` sıfır. Erken dönüşte bu değer ölçülmeden de sıfır olabilir. Diğer girişler, renk denklemi ve kalıcı durum yazımı aynı.

- **Plum** önceki denetimdir. Erken ek değişiklik yapmaz. Geç koşulda duvar öncesindeki çifte en çok yarım ağırlıkla yaklaşır.
- **Sum** son toplamı duvar öncesi Q₀’ya döndürür. Toplam farkı her iki katkıya eşit verir.
- **Balance** aynı toplamla, iki katkının benzerliğine göre düzeltmelerin birbirinden ne kadar ayrılacağını belirler.
- **Coupled** güncel katkının gözlenen değişiminden iki düzeltme hesaplar. Son toplamı Q₀’ya sabitlemez.

Sum ve Balance için Q₀ doğrudan kullanılır. P görünür aralığa kırpıldığında katkıların kırpma öncesindeki dağılımı değişebilir. Coupled’da P ve Q ayrı kırpılır. [Denklem testleri](test_centerline.py) kapalı çözümleri ve simetrileri denetler. Buradaki [yakalama](centerline.py) son RGB8 değerlerini ölçer.

## Ortalama sonuçlar

İki ağda [Orchard](ORCHARDSURFACE.md) ile aynı olaylı ve olaysız çiftler kullanıldı. Düz 30 ve dokulu 30’da 11.172’şer merkez, düz 60’ta 4.746, ışıkta 77.044 merkez izlendi. Elips çekildikten veya ışık girdileri eşitlendikten sonraki altı açık yaşta işaretli hata, olaylı görüntü eksi aynı yöntemin olaysız eşidir. Birimler RGB8 kodu. Üç ölçüde de düşük değer daha iyi.

### İz / zamansal RMS

İz mutlak kanal hatalarının ortalaması. Zamansal RMS, işaretli hatanın ardışık beş değişiminin kare ortalamasının karekökü. İlk açık yaştan önceki değişim dahil değil.

| Ağ ve koşul | V3 | Aspen | Plum | Sum | Balance | Coupled |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,05399 / 0,20930 | 0,05148 / 0,18822 | 0,06949 / 0,27501 | 0,06684 / 0,27353 | 0,05198 / 0,22806 |
| base düz 60 | 0,15399 / 0,13852 | 0,04455 / 0,19547 | 0,06637 / 0,16567 | 0,07697 / 0,28450 | 0,06917 / 0,27414 | 0,07159 / 0,26058 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,49317 / 0,58544 | 0,47750 / 0,58204 | 0,13853 / 0,41190 | 0,13424 / 0,40824 | 0,37319 / 0,47076 |
| base ışık | 0,91545 / 1,33713 | 0,43197 / 0,90838 | 0,40006 / 0,87965 | 0,19553 / 0,68924 | 0,19379 / 0,69134 | 0,34684 / 0,76636 |
| alt düz 30 | 0,07636 / 0,25309 | 0,06805 / 0,18882 | 0,08593 / 0,24004 | 0,06053 / 0,25379 | 0,05109 / 0,22705 | 0,06989 / 0,27689 |
| alt düz 60 | 0,05667 / 0,20415 | 0,05007 / 0,16190 | 0,12007 / 0,25880 | 0,09653 / 0,32744 | 0,08240 / 0,30501 | 0,09437 / 0,32423 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,40306 / 0,60156 | 0,40499 / 0,60140 | 0,21833 / 0,66237 | 0,20986 / 0,66417 | 0,35988 / 0,65964 |
| alt ışık | 0,68943 / 1,08839 | 0,31104 / 0,72326 | 0,29937 / 0,70002 | 0,14179 / 0,53771 | 0,14032 / 0,54449 | 0,28506 / 0,71912 |

### Renk hatası

İşaretli hatanın R−G ve B−G farklarının RMS’si.

| Ağ ve koşul | V3 | Aspen | Plum | Sum | Balance | Coupled |
|---|---:|---:|---:|---:|---:|---:|
| base düz 30 | 0,43177 | 0,31148 | 0,30817 | 0,44681 | 0,43628 | 0,34537 |
| base düz 60 | 0,48119 | 0,27075 | 0,34457 | 0,47088 | 0,44088 | 0,41989 |
| base dokulu 30 | 0,82776 | 0,69257 | 0,67880 | 0,46447 | 0,45681 | 0,62671 |
| base ışık | 1,53725 | 0,84723 | 0,76536 | 0,56463 | 0,56684 | 0,75631 |
| alt düz 30 | 0,36910 | 0,35116 | 0,35641 | 0,31830 | 0,29357 | 0,33441 |
| alt düz 60 | 0,31424 | 0,33143 | 0,42322 | 0,40227 | 0,37195 | 0,38649 |
| alt dokulu 30 | 1,11362 | 0,93131 | 0,88419 | 1,00321 | 1,00329 | 0,91603 |
| alt ışık | 1,86960 | 1,04029 | 0,93025 | 0,64546 | 0,65115 | 0,90972 |

- **Düz duvar.** Balance, alt düz 30’da Plum’a göre üç ölçüyü de düşürdü. Alt düz 60’ta iz ve renk hatası azalsa bile ikisi de V3’ün gerisinde kaldı.
- **Doku.** Base ağda her üç değişiklik de Plum’a göre ortalama izi, dalgalanmayı ve renk hatasını düşürdü. Alt ağda üçü de izi düşürürken dalgalanmayı ve renk hatasını büyüttü.
- **Işık.** Sum ile Balance iki ağda da üç ortalamayı düşürdü. Alt ağda Coupled daha az iz bırakırken RMS’yi 0,70002’den 0,71912’ye çıkardı.

## Erken ve geç koşullar

[Önceki işaretlerdeki](EARLYCONTRAST.md) Z ve P, erken koşulun merkez güveni sıfır ve pozitif alt kümeleridir. W geç duvarı, T ve O iki koşul dışındaki sıfır ve pozitif güveni gösterir. Merkez güveni sıfırken çevrede kullanılabilir bilgi kalabilir.

### Plum’dan farklı piksel-yaş sayısı · erken / geç

En az bir RGB8 kanalı değişmişse o piksel bir kez sayıldı. Ağ başına düz 30’da 17.916 / 49.116, düz 60’ta 10.030 / 18.446, dokulu 30’da 17.664 / 49.368, ışıkta 36.082 / 265.218 erken ve geç piksel-yaş var. İki koşul dışındaki 160.964 ışık örneğinde ve olaysız eşlerin tamamında Plum’a göre değişen kanal sayısı sıfır.

| Ağ ve koşul | Sum | Balance | Coupled |
|---|---:|---:|---:|
| base düz 30 | 10.706 / 6.274 | 10.375 / 6.266 | 3.431 / 2.589 |
| base düz 60 | 5.646 / 2.403 | 5.309 / 2.476 | 2.581 / 630 |
| base dokulu 30 | 14.634 / 23.874 | 14.601 / 23.775 | 11.049 / 3.661 |
| base ışık | 32.976 / 111.861 | 32.953 / 111.648 | 29.302 / 20.835 |
| alt düz 30 | 10.451 / 7.247 | 10.181 / 8.740 | 5.732 / 3.682 |
| alt düz 60 | 7.225 / 2.772 | 7.360 / 3.662 | 3.779 / 1.883 |
| alt dokulu 30 | 15.606 / 22.457 | 15.620 / 23.109 | 11.534 / 10.506 |
| alt ışık | 32.949 / 100.322 | 33.072 / 102.376 | 28.189 / 47.888 |

### Zamansal kare hata değişimi · erken→erken / erken→geç / geç→geç / kalan

Her hücrede dört sayı **yöntem eksi Plum** farkını kod² cinsinden verir. Artı kayıp, eksi kazanç. Çizgi örnek bulunmadığını gösterir. Kalan sütunu yalnız ışıkta var ve en az bir ucunda erken ve geç koşulların ikisi de kapalı olan adımları içerir. Bu dört grubun toplamı, ilgili iki zamansal RMS karesinin farkının 15 × merkez sayısıyla çarpımına eşit.

| Ağ ve koşul | Sum | Balance | Coupled |
|---|---:|---:|---:|
| base düz 30 | +3.776 / +6.093 / −3.132 / — | +3.923 / +6.019 / −3.341 / — | +1.661 / +550 / +568 / — |
| base düz 60 | +3.490 / +868 / −550 / — | +3.285 / +735 / −624 / — | +2.222 / +115 / +543 / — |
| base dokulu 30 | −7.238 / −12.573 / −8.528 / — | −7.426 / −12.631 / −8.785 / — | −6.871 / −12.571 / −190 / — |
| base ışık | — / −334.718 / −60.291 / +49.774 | — / −330.153 / −61.359 / +49.636 | — / −216.396 / −4.863 / +5.755 |
| alt düz 30 | +293 / +3.945 / −3.100 / — | +430 / +3.072 / −4.519 / — | +799 / +1.409 / +984 / — |
| alt düz 60 | +2.531 / +1.485 / −1.151 / — | +2.380 / +1.190 / −1.715 / — | +1.071 / +625 / +1.020 / — |
| alt dokulu 30 | +10.688 / +5.666 / −3.443 / — | +11.307 / +6.415 / −4.409 / — | −1.732 / +1.607 / +12.432 / — |
| alt ışık | — / −211.409 / −36.995 / +16.240 | — / −202.015 / −38.573 / +16.905 | — / −23.403 / +57.728 / −2.997 |

Düz 60’ta Balance, geç koşul sürerken 624 ve 1.715 kod² kazandı. Buna karşın erken koşul sürerken 3.285 ve 2.380 kod², erken koşuldan geç koşula dönüşte 735 ve 1.190 kod² eklendi. Erken bölümdeki kayıp iki ağda da geçişten büyük.

Alt dokuda Balance için erken→geç artışının 5.463 kod²’si Z→W, 952 kod²’si P→W adımlarından geldi. Coupled aynı sahnede en büyük kaybı geç koşul sürerken verdi. Bu yüzden yalnız erken koşuldan çıkışa bakmak her yöntemin zayıf bölümünü yakalamıyor.

## En kötü 5 × 5 pencere · hareket / renk

Her hücre V3’e göre en büyük ek zamansal kare hata ve en büyük ek renk kare hatası toplamını gösterir. Birim kod². İki tepe ayrı aranır. Pencerenin 25 pikseli aynı kareyi ve yaşı paylaşır. Kayıt tek piksel ve mutlak iz tepelerini de içerir.

| Ağ ve koşul | Plum | Sum | Balance | Coupled |
|---|---:|---:|---:|---:|
| base düz 30 | 42 / 50 | 73 / 200 | 75 / 191 | 50 / 125 |
| base düz 60 | 25 / 50 | 54 / 150 | 50 / 150 | 45 / 104 |
| base dokulu 30 | 175 / 109 | 788 / 1.206 | 854 / 1.347 | 76 / 44 |
| base ışık | 165 / 21 | 684 / 1 | 684 / 1 | 95 / 22 |
| alt düz 30 | 44 / 40 | 60 / 75 | 60 / 76 | 100 / 75 |
| alt düz 60 | 30 / 36 | 50 / 73 | 40 / 72 | 48 / 25 |
| alt dokulu 30 | 158 / 210 | 633 / 851 | 722 / 909 | 153 / 179 |
| alt ışık | 534 / 623 | 534 / 623 | 534 / 623 | 534 / 623 |

Base dokuda Balance’ın renk tepesi (106, 128) merkezinde kare 5, yaş 1’de. Tüm pencere Z durumunda. Renk hatası toplamı V3’te 73, Plum’da 66, Sum’da 1.279, Balance’ta 1.420 ve Coupled’da 79 kod². Aynı yerde sonraki karede 20 merkez geç duruma döndü, beşi erken kaldı. Bu adımda zamansal kare hata aynı sırayla 89, 176, 877, 943 ve 137 kod². Balance’ın alt ağdaki hareket tepesi de aynı merkez ve zamanda.

Base ışıkta Sum ve Balance’ın en kötü hareket penceresi (107, 199) merkezinde, kare 7 ve yaş 2’de. Pencerenin 19 merkezi T→W, altısı O→W. Pencerenin hiçbir merkezi erken koşuldan gelmedi. Alt ışıkta (371, 199) merkezindeki +534 kod² tepe ise iki yaşta da iki koşulun tamamen dışında kaldı.

## Dokuda ayrıntı gücü için doğrulanabilen sınır

Eşin işlenmiş görüntüsü, o yöntemle olay olmadan görülecek çıktıdır. Eşitlenmiş ama ham değerleri kaydedilmemiş giriş X, olaylı çıktı Y ve olaysız çıktı B olsun. Aynı merkez, kanal ve yaşlarda ters üçgen eşitsizliği şu sınırı verir.

    | RMS(Y − X) − RMS(B − X) | ≤ RMS(Y − B)

Sağ tarafın dokulu zemindeki gerçek değerleri aşağıda. Bu bir **üst sınır**. Kaynak X’in kendisi bu ölçüm dosyasında bulunmadığından gücün hangi yönde değiştiğini veya mutlak RMS(Y − X) değerini belirlemez. V3 ve Aspen’in olaysız eşleri kendi çıktılarıdır. Dört Plum yolunun seçilmiş olaysız RGB8 değerleri birebir aynıdır.

| Ağ | V3 | Aspen | Plum | Sum | Balance | Coupled |
|---|---:|---:|---:|---:|---:|---:|
| base | 1,28795 | 0,90446 | 0,88288 | 0,43233 | 0,42747 | 0,69284 |
| alt | 1,06611 | 0,79708 | 0,80820 | 0,75025 | 0,75034 | 0,74666 |

### İşlenmiş eşe göre komşu farkları

Aynı kare ve yaşta yatay sağ ve dikey alt RGB farkını hesapladık. Yaş başına 10.458 yatay ve 10.740 dikey çift, toplam 127.188 çift-yaş var. G olaylı, H olaysız eşin RGB fark vektörü. Toplamlar iki yöndeki tüm çiftleri ve yaşları içerir.

- İzdüşüm = Σ(G·H) / Σ‖H‖². Değer 1 iken eş doğrultusundaki toplam korunur. Tek tek kenarlar yine farklı olabilir.
- Norm oranı = √(Σ‖G‖² / Σ‖H‖²). Bağıl hata = √(Σ‖G−H‖² / Σ‖H‖²). Norm oranının 1’den uzaklığı bağıl hatayı aşamaz.
- Zayıf sayısı ‖G‖ < ‖H‖ olanları içerir. Kayıp bunun G = 0 alt kümesi. Ters, G·H < 0 olanları sayar. Yeni, H = 0 iken G ≠ 0 olanları sayar. Bir kenar birden çok sayımda bulunabilir.

| Ağ ve yöntem | İzdüşüm | Norm oranı | Bağıl hata | Zayıf | Kayıp | Ters | Yeni |
|---|---:|---:|---:|---:|---:|---:|---:|
| base V3 | 0,89078 | 0,89675 | 0,15033 | 102.598 | 203 | 1.347 | 683 |
| base Aspen | 0,94537 | 0,94925 | 0,10161 | 79.394 | 281 | 570 | 437 |
| base Plum | 0,94579 | 0,94964 | 0,10109 | 79.161 | 234 | 401 | 387 |
| base Sum | 0,98446 | 0,98562 | 0,05030 | 28.326 | 90 | 27 | 136 |
| base Balance | 0,98438 | 0,98552 | 0,04974 | 26.937 | 65 | 26 | 130 |
| base Coupled | 0,95675 | 0,95922 | 0,08125 | 77.418 | 249 | 172 | 374 |
| alt V3 | 1,08546 | 1,10573 | 0,22740 | 20.215 | 306 | 1.316 | 2.279 |
| alt Aspen | 1,03936 | 1,05016 | 0,15531 | 18.669 | 245 | 260 | 944 |
| alt Plum | 1,03250 | 1,04549 | 0,16749 | 23.070 | 215 | 314 | 807 |
| alt Sum | 0,99914 | 1,01394 | 0,17258 | 12.609 | 151 | 53 | 302 |
| alt Balance | 0,99931 | 1,01410 | 0,17254 | 9.695 | 91 | 63 | 274 |
| alt Coupled | 1,02130 | 1,03373 | 0,16120 | 23.039 | 242 | 153 | 805 |
Alt dokuda Balance’ın izdüşümü 0,99931. Buna rağmen bağıl fark hatası Plum’ın 0,16749 değerinden 0,17254’e yükseldi. İki ucu da erken olan çiftlerde hata 0,25214’ten 0,31860’a çıktı. İki ucu da geç olanlarda 0,12465’ten 0,06828’e indi. Coupled’da toplam bağıl hata azaldı fakat tamamen kaybolan farklar base ağda 234’ten 249’a, alt ağda 215’ten 242’ye yükseldi. Dolayısıyla düşük ortalama iz veya bire yakın izdüşüm her kenarın korunduğunu göstermiyor.

## Kayıt ve tekrar

İki vekil ağ, dört koşul, olaylı ve olaysız eş, 12 kare ve dört yöntem ile **768 yerel yazılımsal Vulkan karesi** ölçüldü. Çözünürlük 384 × 216, güç 3,00. Mesa 25.2.8 llvmpipe ve LLVM 20.1.2 kullanıldı. Bilinen koşullarda yapılan bu çalışma fiziksel GPU süresi, gerçek oyun veya bağımsız ürün sınavı sayılmaz.

[Analiz](centerstats.py) önceki Orchard ikili kaydındaki V3, Aspen, Plum ve işaretleri okur. Yeni dosyanın yönteme göre sırası Plum, Sum, Balance, Coupled. Seçilen 7.497.648 Plum baytı önceki değerlerle aynı. Her ağda 48 AAGE, AROW, RROW satırı kontrol edildi. Fark sütunlarının başlangıcı yeni kayıtta Plum, eski kayıtta V3. [Duvar](evidence/wallcontrast.json) ve [erken](evidence/earlycontrast.json) ölçümlerindeki kontrol toplamları, durumlar, geçişler ve tanıklar da karşılaştırıldı.

[Kayıtta](evidence/centerstats.json) `levels` yaşları, `paths` adımları iki yuvada ayrı tutar. `transitions` iki koşulun birleşimini 0/1 ile gösterir. `contrasts` sağ yöntem eksi sol yöntemdir. `worst_step` zamansal, `worst_chroma` renk, `worst` mutlak hata artışıdır. `edges` her ekseni ve iki ucun erken, geç veya karma olmasını ayırır. Koordinatlar ve kareler sıfırdan, yaş birden başlar.

Önceden kaydedilen sonuçları Odak dizininden test etmek için çalıştırın.

```bash
taskset -c 1 python3 -B -m unittest test_centerline test_centerstats
```

Tam tekrar için [Orchard çalışmasının](ORCHARDSURFACE.md) `latest` dizinini, aynı araç zincirini ve yeni bir hedef dizin kullanın. Son komut ölçüm kaydını yeniden üretir.

```bash
set -euo pipefail
fresh=$(mktemp -d)
taskset -c 1 python3 -B centerline.py "$latest" "$fresh/center"
taskset -c 1 python3 -B centerstats.py "$latest" "$fresh/center"
```
