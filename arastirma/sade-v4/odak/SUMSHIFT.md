# 20. seri için ön deney · X ve Q ile eksik renk miktarını kestirmek

[İşlemci deneyi](sumshift.py) güç 3,00’da Larch’ın ortak parlaklık isteğini ve Jasper hareket düzeltmesini korur. Ek rengin yönü yalnız X ile Q’dan gelir. Larch’ın parlaklık hesabı hâlâ P’yi ve onarılmış çifti kullanır. Çalışma yeni bir shader, eğitim veya sahne sınavı içermez.

## Sonuç

**İki ek de Larch’a göre yeni bir güven duyarlılığı getiriyor.** X, P ve Q sabitken güvenin %100’den %75’e inmesi tam ekte 32.768 merkezin yaklaşık %42’sinde bir koddan büyük renk adımı üretti. Ek bir kez daha boşlukla çarpıldığında bu ilk sıçrama azaldı. Güven %25’ten %0’a inerken aynı ağırlıklı ek bu kez merkezlerin yaklaşık %62’sinde sıçradı.

Q sabitse iki ek de Alder’daki P duyarlılığının büyük kısmını önlüyor. Aynı özelliği zaten taşıyan Larch’a göre ise yarı güvende Q hareketi, ters hareket ve tutarlı dolgu sınamalarının **iki slotunda da** son RGB8 adım sayıları arttı. Sıfır güvende 0,6 F dolgusunda adım sayısı slot 0’da 121’den 93’e düştü, slot 1’de 113’ten 123’e yükseldi. İkinci slotun tepesi de üç koddan dört koda çıktı. Bu banka iki formülden birini genel iyileşme saymayı desteklemiyor.

[19. seri kaydıyla](evidence/groveprobe.json) Reed, Willow, Larch ve Alder için ortak 2.191 alan birebir eşleşti. Bu sayıya örnek sayıları, denetim kümeleri, olaylar, tepeler ve tepe konumları dahil. Beş test geçti. Fiziksel GPU, gerçek kare dizisi ve görsel kalite ölçülmedi.

## İki düzeltme

X giriş, P ilk geçiş, Q ikinci geçiştir. g = 1 − c boşluk ağırlığı, c mevcut güvendir. C(z) = z − ort(z). [Larch](GROVE-PLAN.md) için U gerçek, V onarılmış çiftten elde edilen sınırlandırılmış istektir. A = U + ort(V − U). [16 terimli sabit çözümün](groveplan.py) son ağırlığından α = 1,1220703125 alınır.

    e = α [2 / (2 − 0,4g) − 1] C(Q − X)
    Larch      A
    Tam ek     A + e
    Ağırlıklı  A + g e

[Asıl hesap](grovemodel.py) yerel bir işlev kopyasında çalışır. Larch’ın Jasper hareketi de eklenmiş vektörü son [RGB korumasının](rgbprojection.py) hemen önünde yakalanır. Ek renk aynı noktada toplanır. Bütün yolların çıkışı Q ile korunan düzeltmenin toplamıdır. İki ekte de ortalama sıfırdır. Koruma ortak parlaklığı kaydırabilir ve gerekli olduğunda renk yönünü de değiştirebilir. Bu yüzden yalnız koruma öncesi parlaklık sabittir.

İki gerçek katkı F’ye eşitse, eksik tarafta c F + 0,6g F kalır. Ara kesme yoksa Q − X = (2 − 0,4g) F. Son koruma öncesi X’e göre renk farkı tam ekte 2α C(F), ağırlıklı ekte α [2 − 0,4g(1 − g)] C(F) olur. Yarı güvende bu katsayılar sırasıyla 2α ve 1,9α. Buna karşılık **Q’daki bağımsız** bir kodluk renk hatasının katsayısı Larch’ta α, tam ekte yaklaşık 1,247, ağırlıklı ekte 1,184. Sıfır güvende iki ek birebir aynı ve bu katsayı yaklaşık 1,403. Eşit katkı varsayımı yanlışsa hata da büyüyebilir.

## Sınama

[Önceden sabitlenmiş 32.768 merkez](test_nullprobe.py) ve hareketlerin SHA-256 özeti `fe78675138d240a3237ad6dd207160d4624d96c82b88f1084613b0300294f6a5`. NumPy FP64 kullanılır. Her merkezde üç kanal ve iki işaret, toplam 196.608 deneme vardır. Her denemede X sabit kalır. [Önceki kurulum](gapprobe.py) uyarınca ilk gözlenen katkı slot 0’da P − X ve slot 1’de Q − P. Yaş sıfır. Tam güvende geçmiş kullanılabilir ve merkez değişimi sıfırdır. Diğer güvenlerde geçmiş kapalıdır. Bu seçimde Jasper’ın hareket terimi sıfır kalır. [Ayrı test](test_sumshift.py) etkin geçmişle hareketin iki ekte de çalıştığını sınar.

- **P, Q ve ters** deneylerinde sırasıyla P tek başına, Q tek başına veya P ve Q ters yönde ±1 kod oynatılır. Bunlar eksik katkı modeline uyma zorunluluğu taşımayan duyarlılık denemeleridir.
- **Tutarlı dolgu** deneyinde gözlenen F’nin bir kanalı ±1 kod değişir. Karşı katkı %50 güvende 0,8 F, %0 güvende 0,6 F olarak yeniden kurulur. İlk slotta F, ikinci slotta dolgu önce X’e eklenir. İki geçiş ayrı ayrı kesilir. Sıfır güven için [eski yordam](gapprobe.py) aynen çağrılır. Bu koşulda F hareketi Q’da bir kodu aşabilir.
- **Faz ve güven** deneylerinde X, P ve Q yerinde kalır. Sadece slot ya da güven yüzdesi değişir. Dolgudaki faz karşılaştırmasında ise F’nin kaynağı da değiştiğinden bu sonuç ayrı tutulur.

Adım, R−G ve B−G değişimlerinin mutlak değerlerinin büyüğüdür. Her yöntemden bağımsız hesaplanan V3 vekilinin FP16 → RGB8 adımı sıfırsa bir kodu aşan yeni olay sayılır. Ham, yalnız FP16 ve FP16 → RGB8 sütunlarının hepsi bu **aynı** V3 kümesini kullanır. İlk iki adımda sayısal eşitlik payı 10⁻¹⁰ kod, son adımda eşik tam bir koddur. FP16’dan sonra çarpma FP64’te yapılır ve eşit uzaklıkta çift tamsayıya yuvarlanır. Her deneme en çok bir olay üretir. V3 yöntemlere girdi olmaz.

## Tek kod hareketi ve tutarlı dolgu

Hücrelerde bir kodu geçen olay sayıları **ham / FP16 / FP16 → RGB8** sırasındadır. V3 sabit sütunu her satırın paydasıdır. Tam güvende iki slot da aynı sonuçları verir.

| Hareket | Güven (%) | Slot | V3 sabit | Larch | Alder | Tam ek | Ağırlıklı |
|---|---:|---:|---:|---:|---:|---:|---:|
| P | 100 | 0, 1 | 162.196 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Q | 100 | 0, 1 | 2.424 | 2.424 / 2.401 / 519 | 2.424 / 2.401 / 519 | 2.424 / 2.401 / 519 | 2.424 / 2.401 / 519 |
| Ters | 100 | 0, 1 | 2.695 | 2.695 / 2.671 / 681 | 2.695 / 2.671 / 681 | 2.695 / 2.671 / 681 | 2.695 / 2.671 / 681 |
| P | 50 | 0 | 162.196 | 0 / 0 / 0 | 26.107 / 24.138 / 11.512 | 0 / 0 / 0 | 0 / 0 / 0 |
| P | 50 | 1 | 162.196 | 0 / 0 / 0 | 22.163 / 20.565 / 10.582 | 0 / 0 / 1 | 0 / 0 / 0 |
| Q | 50 | 0 | 2.424 | 2.424 / 2.386 / 469 | 1.759 / 1.632 / 434 | 2.311 / 2.310 / 618 | 2.399 / 2.398 / 567 |
| Q | 50 | 1 | 2.424 | 2.424 / 2.397 / 514 | 1.847 / 1.758 / 554 | 2.311 / 2.310 / 725 | 2.399 / 2.397 / 614 |
| Ters | 50 | 0 | 2.695 | 2.695 / 2.665 / 466 | 1.774 / 1.662 / 409 | 2.567 / 2.568 / 712 | 2.669 / 2.668 / 620 |
| Ters | 50 | 1 | 2.695 | 2.695 / 2.662 / 611 | 2.133 / 2.028 / 951 | 2.567 / 2.568 / 837 | 2.669 / 2.668 / 718 |
| F | 50 | 0 | 7.237 | 140 / 140 / 113 | 105 / 104 / 67 | 132 / 134 / 116 | 141 / 139 / 117 |
| F | 50 | 1 | 18.614 | 139 / 135 / 117 | 125 / 124 / 80 | 138 / 142 / 128 | 142 / 139 / 129 |
| P | 0 | 0 | 162.196 | 0 / 0 / 0 | 0 / 0 / 651 | 0 / 0 / 0 | 0 / 0 / 0 |
| P | 0 | 1 | 162.196 | 0 / 0 / 0 | 0 / 0 / 3.857 | 0 / 0 / 0 | 0 / 0 / 0 |
| Q | 0 | 0 | 2.424 | 2.424 / 2.395 / 482 | 1.570 / 1.555 / 549 | 2.008 / 2.021 / 810 | 2.008 / 2.021 / 810 |
| Q | 0 | 1 | 2.424 | 2.424 / 2.392 / 545 | 1.694 / 1.687 / 741 | 2.008 / 2.021 / 830 | 2.008 / 2.021 / 830 |
| Ters | 0 | 0 | 2.695 | 2.695 / 2.662 / 626 | 710 / 719 / 493 | 2.244 / 2.260 / 990 | 2.244 / 2.260 / 990 |
| Ters | 0 | 1 | 2.695 | 2.695 / 2.651 / 702 | 2.001 / 2.001 / 1.315 | 2.244 / 2.260 / 989 | 2.244 / 2.260 / 989 |
| F | 0 | 0 | 5.328 | 162 / 162 / 121 | 39 / 39 / 23 | 119 / 119 / 93 | 119 / 119 / 93 |
| F | 0 | 1 | 16.730 | 160 / 160 / 113 | 73 / 73 / 63 | 152 / 152 / 123 | 152 / 152 / 123 |

Ham ve son sayımlar aynı yönde değişmeyebiliyor. Örneğin Q hareketinde %50 güven ve slot 0 için ham sayı 2.424’ten 2.311’e inerken son RGB8 sayısı 469’dan 618’e yükseliyor. Yuvarlama sonrasında kalan farkı yalnız tepe veya yalnız ham sayımla değerlendirmek bu değişimi kaçırır.

### Bir yuvarlama örneği

P hareketinde %50 güven, slot 1, tam ek için tek yeni olay sıfır tabanlı merkez 21137’dedir. P’nin yeşili 36’dan 35’e iner. V3 her iki durumda da (234, 37, 124) verir. Tam ek çıkışının üç kanalı ham olarak aynı miktarda, yaklaşık 1,00357 kod artar. Ham renk adımı 1,43 × 10⁻¹⁴ koddan küçük, FP16 renk adımı 0,03113 koddur. Son yuvarlama (240, 40, 128) değerini (241, 42, 128) yapar. B−G iki kod azalır.

### Larch’a göre değişen olaylar

İlk iki sonuç sütunu, aynı karşılaşmalarda **eklenen / giderilen** son RGB8 olaylarını verir. Son sütundaki tepe kodları Larch / Alder / tam ek / ağırlıklı sırasındadır.

| Hareket | Güven (%) | Slot | Tam ek | Ağırlıklı | Tepe |
|---|---:|---:|---:|---:|---:|
| P | 50 | 0 | 0 / 0 | 0 / 0 | 1 / 3 / 1 / 1 |
| P | 50 | 1 | 1 / 0 | 0 / 0 | 1 / 3 / 2 / 1 |
| Q | 50 | 0 | 462 / 313 | 428 / 330 | 3 / 3 / 3 / 3 |
| Q | 50 | 1 | 548 / 337 | 436 / 336 | 3 / 3 / 3 / 3 |
| Ters | 50 | 0 | 566 / 320 | 488 / 334 | 3 / 3 / 3 / 3 |
| Ters | 50 | 1 | 632 / 406 | 525 / 418 | 3 / 4 / 3 / 3 |
| F | 50 | 0 | 33 / 30 | 32 / 28 | 3 / 3 / 3 / 3 |
| F | 50 | 1 | 25 / 14 | 25 / 13 | 3 / 3 / 3 / 3 |
| P | 0 | 0 | 0 / 0 | 0 / 0 | 1 / 2 / 1 / 1 |
| P | 0 | 1 | 0 / 0 | 0 / 0 | 1 / 2 / 1 / 1 |
| Q | 0 | 0 | 648 / 320 | 648 / 320 | 3 / 4 / 3 / 3 |
| Q | 0 | 1 | 630 / 345 | 630 / 345 | 3 / 3 / 3 / 3 |
| Ters | 0 | 0 | 756 / 392 | 756 / 392 | 3 / 4 / 3 / 3 |
| Ters | 0 | 1 | 722 / 435 | 722 / 435 | 3 / 4 / 3 / 3 |
| F | 0 | 0 | 33 / 61 | 33 / 61 | 3 / 3 / 3 / 3 |
| F | 0 | 1 | 41 / 31 | 41 / 31 | 3 / 3 / 4 / 4 |

## Aynı merkezde slot ve güven

X, P ve Q sabitken slot 0’dan slot 1’e geçişte %50 güven için 32.768 merkezde bir kodu aşan RGB8 olay sayısı Larch’ta 1, Alder’da 28.040, tam ekte 0, ağırlıklı ekte 1. İki ekte de ham renk adımı bütün güven düzeylerinde 10⁻¹⁰ kodun altındaydı. Yalnız güven değiştiğinde eklerin katsayısı da değişiyor. Aşağıdaki hücreler **slot 0 / slot 1** için bir kodu geçen RGB8 olaylarını gösterir.

| Güven (%) | Larch | Alder | Tam ek | Ağırlıklı |
|---|---:|---:|---:|---:|
| 100 → 75 | 1 / 0 | 20.433 / 20.847 | 13.915 / 13.945 | 1.909 / 1.955 |
| 75 → 50 | 0 / 0 | 22.497 / 22.545 | 14.734 / 14.778 | 11.646 / 11.698 |
| 50 → 25 | 0 / 1 | 18.935 / 20.114 | 15.258 / 15.230 | 17.490 / 17.518 |
| 25 → 0 | 4 / 2 | 24.031 / 24.184 | 15.103 / 15.218 | 20.334 / 20.411 |

Bu son karşılaştırmada güven değişirken dolgu ve dolayısıyla Q yeniden hesaplanmaz. Deney katsayının tek başına ne kadar etkili olduğunu gösterir. Gerçek karelerde aynı anda Q’nun da değişmesi bu etkiyi azaltabilir veya artırabilir.

## Tekrar

Depo kökünden çalıştırılır. İlk komut yalnız [bu deneyin kaydını](evidence/sumshift.json) üretir. İkinci komut ölçümü, denetimleri ve örnek formülleri doğrular.

```sh
source /workspace/scratch/env.sh
cd arastirma/sade-v4/odak
taskset -c 3 nice -n 10 python3 -B sumshift.py
taskset -c 3 nice -n 10 python3 -B test_sumshift.py
```

Kayıtta yöntem sırası Reed, Willow, Larch, Alder, tam ek (`full`) ve ağırlıklı ek (`weighted`). `ordinary.results` bağımsız hareketleri, `single` ve `half_trust` tutarlı dolguyu taşır. `raw_over`, `half_over`, `new` üç aşamadaki sayılardır. `vs_larch` aynı denemeler içinde eklenen ve giderilen olayları ayırır. `new_rgb_stable` V3’ün üç kanalının da sabit olduğu dar kümeyi verir. `phase_change` için tek karşılaştırma olduğundan `worst` alanındaki yalnız ilk öge, merkez indeksi, anlamlıdır. `phase_all` V3 süzmesi olmadan tüm merkezleri kapsar.
