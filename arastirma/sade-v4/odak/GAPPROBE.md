# 15. seri · Eksik katkı ve faz duyarlılığı

## Işık değişiminden sonraki ikinci ve üçüncü kare

[Önceki yerel yazılımsal Vulkan kaydı](evidence/gaptrace.json) Helium içindir. 18 karşılaşmanın her birinde 77.044 piksel izlendi. Her yaşta 1.386.792 ölçüm hem olay görüntüsünde hem de aynı duvarın olay içermeyen eşinde var. İlk karede olay görüntüsünün 1.232.704 ölçümünde boşluk ağırlığı 1, 72.164’ünde 0, 81.924’ünde ikisinin arasındaydı. Bu karede hiçbir noktada geçmiş kullanılabilir değildi.

**İkinci ve üçüncü karelerin ikisinde de ölçülen bütün noktalarda boşluk ağırlığı sıfır ve geçmiş kullanılabilir.** Bu iki karede ışık terimini kaldırmak veya tek katkıyı iki kez kullanmak çıkışı hiçbir kanalda değiştirmedi. Geçmiş düzeltmesini kapatmak farklı sonuç verdi.

| Kare | Helium ortalama iz | Geçmiş düzeltmesiz iz | Tepe değişimi | İyileşen / kötüleşen olay |
|---|---:|---:|---:|---:|
| 2 | 0,507054 | 0,507004 | 9 → 9 | 3 / 0 |
| 3 | 0,233500 | 0,034196 | 6 → 5 | 6 / 0 |

İz, olay ile duvar eşi arasında kanal başına ortalama mutlak farktır. Tepe tek kanaldaki en büyük farktır. İkinci karede geçmiş düzeltmesini kapatmanın etkisi küçükken üçüncü karede daha belirgindir. Kayıtta önceki merkez farkı yoktur. Geçmişin kullanılabilir olması bu farkın sıfır olduğunu göstermez. Helium’un yerel ortalamalarıyla aynı yaşa ait CI değerleri arasındaki en büyük fark 0,00001298 koddur. Buradaki sayılar yeni adayların Vulkan sonuçları değildir.

## Sabit merkezde işlemci deneyi

[Betik](gapprobe.py), [14. serinin önceden sabitlenmiş](NULLPROBE.md) 32.768 merkezini, her merkez için üç kanalı ve iki yönü kullanır. Girdi ile değişimlerin SHA-256 özeti `fe78675138d240a3237ad6dd207160d4624d96c82b88f1084613b0300294f6a5`. Adaylar 0f8b89a sürümündedir. Güç 3,00, NumPy FP64. Eğitim görüntüleri okunmadı. Önceki kayıtlar değiştirilmedi.

Her karşılaşmada X sabittir. P koşulunda ilk görüntü P bir kod değişir, ikinci görüntü Q sabittir. Q koşulunda P sabitken Q bir kod değişir. Ters koşulunda P ve Q birer kod zıt yönde değişir. Her koşulda 196.608 karşılaştırma vardır. İki fazda yeni katkı sırasıyla A = P − X ve B = Q − P’dir. Fazlar 0 ve 1 olarak adlandırılır.

Güven yüzdesi 100 × (1 − boşluk ağırlığı) anlamındadır. Tam güvende yaş sıfır, geçmiş kullanılabilir ve önceki merkez farkı sıfırdır. Diğer ağırlıklarda geçmiş kapalıdır. Ara ağırlıklar duyarlılığı yalıtmak için elle verildi. Işık deneyinde bu üç değerin ayrı ayrı hangi sıklıkta gerçekleştiği ölçülmedi. Özellikle ikinci ve üçüncü karelerde bu ara değerler gözlenmedi.

Her yöntemden gelen sonuç FP16 ardından RGB8’e yuvarlanır. Adım, R−G ve B−G farklarındaki mutlak değişimin büyüğüdür. “Yeni” adımlarda ayrı hesaplanan V3 vekilinin adımı sıfırken adayınki bir kodu aşar. V3 hiçbir adaya girdi olmaz. Bu koşul P, Q ve Ters için sırasıyla 162.196, 2.424 ve 2.695 karşılaşmada sağlanır. Üç RGB kanalının da sabit kaldığı daha dar küme [ölçüm dosyasında](evidence/gapprobe.json) ayrıca gösterilir.

## Güven azaldığında

Her hücre faz 0 / faz 1 biçiminde yeni adım sayısını verir. Tam güvende her pikselde Zircon ve Galena’nın Helium’a, Opal ve Umber’ın Horizon’a eşitliği yuvarlama öncesinde doğrulandı. Eski iki yöntemin her iki uç ağırlıktaki tüm sayımları, tepeleri ve tepe konumları da önceki kayıtla eşleşti. Burada sabit merkez veya kapalı geçmiş nedeniyle zamansal düzeltme sıfırdır. Aynı kökten gelen adaylar bundan dolayı bütün tablolarda aynı sonucu verir.

| Değişim | Güven | Helium | Horizon | Zircon ve Galena | Opal ve Umber |
|---|---:|---:|---:|---:|---:|
| P | %100 | 1 / 1 | 0 / 0 | 1 / 1 | 0 / 0 |
| P | %75 | 372 / 983 | 641 / 951 | 38 / 552 | 64 / 321 |
| P | %50 | 1.173 / 2.996 | 1.508 / 1.607 | 199 / 3.030 | 315 / 2.224 |
| P | %25 | 2.769 / 3.175 | 2.752 / 2.513 | 257 / 6.687 | 231 / 6.157 |
| P | %0 | 4.372 / 4.412 | 4.372 / 4.412 | 530 / 11.015 | 427 / 11.634 |
| Q | %100 | 562 / 562 | 446 / 446 | 562 / 562 | 446 / 446 |
| Q | %75 | 513 / 548 | 454 / 441 | 501 / 565 | 369 / 482 |
| Q | %50 | 434 / 500 | 405 / 379 | 438 / 533 | 298 / 404 |
| Q | %25 | 359 / 444 | 339 / 401 | 314 / 442 | 247 / 369 |
| Q | %0 | 325 / 346 | 325 / 346 | 183 / 413 | 180 / 413 |
| Ters | %100 | 704 / 704 | 578 / 578 | 704 / 704 | 578 / 578 |
| Ters | %75 | 502 / 864 | 437 / 760 | 622 / 900 | 487 / 749 |
| Ters | %50 | 417 / 953 | 339 / 742 | 654 / 908 | 396 / 659 |
| Ters | %25 | 365 / 782 | 323 / 624 | 558 / 755 | 467 / 666 |
| Ters | %0 | 324 / 524 | 324 / 524 | 535 / 717 | 515 / 727 |

### Yalnız faz veya güven değişirse

İlk tabloda tek kanal oynuyordu. Bu ek ölçümde X, P ve Q her biri başlangıç değerinde kalır. Faz 0 ve 1 arasında bir kodu aşan renk farkı veren merkez sayısı / tepe kodu aşağıdadır. V3 vekili fazdan ve güven ayarından bağımsız olduğundan 32.768 merkezde de sabit kalır.

| Güven | Helium | Horizon | Zircon ve Galena | Opal ve Umber |
|---:|---:|---:|---:|---:|
| %100 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| %75 | 23.495 / 28 | 24.053 / 29 | 16.951 / 34 | 17.300 / 34 |
| %50 | 28.367 / 55 | 28.444 / 56 | 24.170 / 47 | 24.278 / 47 |
| %25 | 30.325 / 57 | 30.337 / 57 | 27.534 / 54 | 27.625 / 55 |
| %0 | 31.082 / 57 | 31.082 / 57 | 29.334 / 56 | 29.383 / 56 |

### Yalnız tek katkı bilindiğinde

Önceki tablolarda P ve Q bağımsız olarak oynatılıyordu. Burada faz 0’da F = A, faz 1’de F = B alınır. Eksik katkı 0,6 F ile doldurulur. İlk fazın P değeri X + F, ikinci fazınki X + 0,6 F’dir. İkinci katkı P’ye eklenir. Her geçiş ayrı sınırlanır. Q iki durumda da sınırlanmış X + 1,6 F sonucunu verir. Bu eşitlik betikte denetlenir. Hesaba giren gözlem, sınırlandırılmış ara görüntülerin farkından yeniden çıkarılır. Gerçek geçişin başka duvar, hareket veya komşuluk düzeltmeleri burada yoktur.

Güven sıfırken gözlenen F’nin yalnız bir kanalını ±1 kod değiştirip eksik katkıyı yeniden hesapladık. V3 vekiline de yeni P ve Q verildi. Hücreler yeni adım sayısı / tepe kodudur.

| Faz | V3 rengi sabit | Helium | Horizon | Zircon ve Galena | Opal ve Umber |
|---|---:|---:|---:|---:|---:|
| 0 | 5.328 | 12 / 2 | 12 / 2 | 118 / 4 | 114 / 4 |
| 1 | 16.730 | 38 / 4 | 38 / 4 | 84 / 4 | 78 / 4 |

## Bulguların sınırı

* P bir kod değişip Q sabitken tam güven iki fazı eşitliyor. Güven sıfıra indiğinde ilk fazda 4.372 adım 530 ve 427’ye düşüyor. İkinci fazda 4.412 adım 11.015 ve 11.634’e yükseliyor. Aynı değişim A ve B’yi zıt yönlere götürür. Bu yüzden yalnız bir faza bakarak duyarlılığın azaldığı söylenemez.
* **0,6 F dolgusunda iki fazda da yeni adım sayısı arttı.** İlk fazda 12’den 118 ve 114’e, ikinci fazda 38’den 84 ve 78’e çıktı. P ile Q birlikte oluştuğunda ilk fazdaki düşüş tekrarlanmadı. Fazlar farklı sayıda V3-sabit karşılaşma içerdiğinden ham sayıları yalnız kendi fazlarında kıyaslamak gerekir.
* Sabit X, P ve Q ile faz değişiminde kısmi güvende ve sıfır güvende adaylar daha az merkezi etkiledi. Ancak %75 güvende en yüksek fark 28–29 koddan 34 koda çıktı. Fazı sabit tutup yalnız güveni %100’den %75’e düşürdüğümüzde ise Zircon ve Galena için iki fazda 8.929 ve 15.723, Opal ve Umber için 9.280 ve 15.474 merkezde bir kod aşıldı. Bu değerler görüntülerin kendi içindeki A ve B farklarını da taşır. Bunlar ardışık gerçek karelerin hareket tahmini değildir.
* Tek katkılı dolgu ile faz değişiminde F de değişir. Yalnızca 40 merkezde V3 rengi sabitti. Bu küçük alt kümede Helium ve Horizon 10, Zircon ve Galena 24, Opal ve Umber 26 yeni adım üretti. Bu alt kümeyi 32.768 merkezin tamamına genellemek uygun değildir.

Ara değerler, ayrı fazlar, koyu ve kalan merkezler, üç kanalın sabit olduğu daha dar karşılaştırma, ham tepeler ve yuvarlama etkileri [ölçüm kaydındadır](evidence/gapprobe.json). `ordinary.results` tek kanal değişimlerini, `ordinary.phases` aynı girdide faz değişimini, `ordinary.ramps` aynı fazda 25 puanlık güven düşüşlerini tutar. `single` altında 0,6 F dolgusu yer alır. Faz ve güven karşılaştırmalarında V3 vekili değişmediğinde `new` bir kodu aşan merkezleri sayar. `single.phase_all` ise V3 koşulu uygulamadan tüm faz farklılıklarını sayar. Ölçüm seçim veya model güncellemesi için kullanılmadı.

## Tekrar

Depo kökünden tek işlemci çekirdeğinde çalıştırılır. İlk komut 15. seri tanısını yeniler. İkinci komut eski kayıtların özetlerini, önceki iki kontrolün sayımlarını, alt grupları, tam güven eşitliklerini ve dolgu hesabını doğrular.

```bash
source /workspace/scratch/env.sh
python3 -B arastirma/sade-v4/odak/gapprobe.py
python3 -B arastirma/sade-v4/odak/test_gapprobe.py
```
