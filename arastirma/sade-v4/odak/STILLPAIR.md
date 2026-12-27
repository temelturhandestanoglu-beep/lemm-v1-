# Geçerli geçmişte iki katkıyı birlikte geri alma

**Yarı geri alma sekiz koşulun tamamında altı yaşın ortalama izini, zamansal RMS’yi ve sıfırdan uzaklaşmayı V3’ün altında tuttu.** Dokulu duvarda iki ağın da en kötü 5 × 5 geçişini büyüttü. Tam geri alma dokulu duvarda iki ağda da V3’ten yüksek zamansal RMS verdi. Bu sonuçlar önceki sekiz koşuldaki kaybın nedenini inceleyen dar bir tanıdır. Yeni bir aday seçilmedi.

## Müdahale

[Önceki incelemede](GLADESURFACE.md) base ağının düz duvarlarında ilk enerji katsayısı k hep sıfırdı. [Bu deneyde](stillpair.py) k kullanmayan Beech’in geçici kopyalarında, duvar çevresinden düzeltme yapılmadan önceki iki değeri kullandık. Bunlar ilk geçiş P₀ = g_first ve ikinci geçiş Q₀ = g_both. İkisi de mevcut karenin aynı gölgelendiricisinde hazır. Duvar düzeltmesinden sonra, gösterim tonu hesaplanmadan hemen önce iki geçişe aynı ağırlık uygulanır.

    P′ = (1−w)P + w kırp(P₀,0,1)
    Q′ = (1−w)Q + w kırp(Q₀,0,1)

Yarı geri alma için w = 0,5, tam geri alma için w = 1. Koşul güç 3,00, grup içi çalışma, geçerli geçmiş, boşluk sıfır, g_new pozitif, hareket uzunluğu 0,25 pikselin altında ve v4_change sıfır. Diğer durumlarda Beech’in akışı aynen kalır. v4_change = 0 her zaman önceki rengin ölçüldüğü anlamına gelmez. Beş konumda uyum yüksekse joined erken dönerek bu değeri sıfıra ayarlıyor. Ayrı bir renk okuması eklenmedi. Ton katsayıları, etki gücü, hareket koruması, geçmiş yazımı ve RGB sınırları aynı.

## Eşlenmiş altı kare

Her hücrede **ortalama mutlak iz / zamansal RMS** var. Aynı yöntemin aynı merkezdeki olay ve olaysız eşinin RGB8 kanal farkı e. İz altı yaşta |e| ortalaması. Zamansal RMS beş geçişte e değişiminin kare ortalamasının kökü. Düşük değer daha iyi. Beech doğrudan kontrol. Maple, ilk enerji kuralının önceki etkisini görünür tutuyor.

| Ağ ve koşul | V3 | Beech | Maple | Yarı | Tam |
|---|---:|---:|---:|---:|---:|
| base düz 30 | 0,12428 / 0,19408 | 0,06587 / 0,23136 | 0,06587 / 0,23136 | 0,03027 / 0,16100 | 0,02511 / 0,15392 |
| base düz 60 | 0,15399 / 0,13852 | 0,04564 / 0,14286 | 0,04564 / 0,14286 | 0,02568 / 0,13048 | 0,02091 / 0,13048 |
| base dokulu 30 | 0,89595 / 0,60980 | 0,64118 / 0,58530 | 0,64118 / 0,58532 | 0,46419 / 0,59150 | 0,28730 / 0,67903 |
| base ışık | 0,91545 / 1,33713 | 0,56919 / 0,97677 | 0,55145 / 0,90652 | 0,43320 / 1,01037 | 0,29902 / 1,07739 |
| alt düz 30 | 0,07636 / 0,25309 | 0,05545 / 0,21864 | 0,06415 / 0,24845 | 0,03500 / 0,18236 | 0,02907 / 0,19193 |
| alt düz 60 | 0,05667 / 0,20415 | 0,03068 / 0,16740 | 0,04865 / 0,24577 | 0,01929 / 0,13612 | 0,02060 / 0,15164 |
| alt dokulu 30 | 0,72260 / 0,65703 | 0,56375 / 0,62353 | 0,56240 / 0,62460 | 0,42043 / 0,62087 | 0,27033 / 0,66979 |
| alt ışık | 0,68943 / 1,08839 | 0,42986 / 0,81200 | 0,37016 / 0,58993 | 0,33005 / 0,81717 | 0,22734 / 0,84718 |

## Geçerli geçmiş neyi değiştiriyor?

Her kanalda iki yaş arasında sıfırdan uzaklaşma, mutlak hatada artış ile işaret değişiminde iki mutlak hatanın küçüğünün toplamı. Geri dönüş de mutlak hatadaki azalışa aynı işaret değişimi payını ekler. İkisinin toplamı |Δe| eder. Bunlar kare hata ile farklı soruları yanıtlar. Hızlı bir dönüşte uzaklaşma sıfır, kare hata büyük olabilir.

Aşağıda **önceki ve şimdiki geçmiş geçerliyken uzaklaşma / geri dönüş** toplamları var. Birim kanal kodu. Satırların merkez sayıları farklı. Geçerlilik sınıfları önceki gerçek Vulkan işaretlerinden alındı. Her iki uç geçerli olduğunda da müdahalenin diğer koşulları ayrıca gerekiyor.

| Ağ ve koşul | V3 | Beech | Yarı | Tam |
|---|---:|---:|---:|---:|
| base düz 30 | 3.840 / 1.305 | 1.925 / 3.764 | 396 / 862 | 0 / 577 |
| base düz 60 | 591 / 158 | 18 / 973 | 0 / 227 | 0 / 0 |
| base dokulu 30 | 6.242 / 22.127 | 1.656 / 18.372 | 1.063 / 9.996 | 0 / 2.247 |
| base ışık | 23.771 / 162.085 | 8.906 / 111.186 | 4.312 / 56.242 | 0 / 0 |
| alt düz 30 | 1.863 / 2.983 | 1.520 / 2.247 | 521 / 1.300 | 0 / 1.256 |
| alt düz 60 | 315 / 629 | 401 / 442 | 6 / 71 | 0 / 207 |
| alt dokulu 30 | 7.256 / 19.188 | 1.996 / 16.687 | 1.187 / 10.960 | 0 / 5.667 |
| alt ışık | 20.252 / 127.315 | 1.576 / 75.596 | 737 / 36.929 | 0 / 0 |

Tam geri almada iki uç geçerliyken sekiz satırın tamamında uzaklaşma sıfıra indi. Buna karşılık geçmişin ilk kez geçerli olduğu anda daha keskin bir dönüş görüldü. Dokulu 30'da geçersizden geçerliye geçen merkezlerde toplam zamansal kare hata Beech → yarı → tam sırasıyla base ağda 17.811 → 28.792 → 56.249, alt ağda 22.739 → 27.767 → 43.818 kod². Bu artış tam geri almada sonraki kazancın önüne geçti. Base aydınlanmada tam geri almanın bütün zamansal kare hatası ilk geçişte toplandı. İkinci yaştan itibaren olay ile eşinin tüm kanalları eşleşti.

## En kötü yerler

Her hücrede V3’e göre tek geçişteki **en yüksek piksel / 5 × 5 pencere kare hata artışı** var. Kanal toplamı kod². Pencerenin tüm merkezleri aynı gerçek karede aynı yaşta. Her yöntem için en yüksek değer ayrı konumda olabilir.

| Ağ ve koşul | Beech | Yarı | Tam |
|---|---:|---:|---:|
| base düz 30 | 2 / 47 | 1 / 25 | 1 / 25 |
| base düz 60 | 2 / 25 | 1 / 25 | 1 / 25 |
| base dokulu 30 | 30 / 112 | 48 / 181 | 121 / 426 |
| base ışık | 43 / 184 | 129 / 422 | 312 / 945 |
| alt düz 30 | 2 / 39 | 2 / 39 | 3 / 39 |
| alt düz 60 | 3 / 25 | 3 / 15 | 3 / 21 |
| alt dokulu 30 | 13 / 67 | 31 / 158 | 83 / 413 |
| alt ışık | 49 / 603 | 49 / 603 | 75 / 603 |

* Base dokulu 30'da (52,147) konumunda 3 numaralı karede, üçüncü yaşa geçerken geçmiş ilk kez geçerli. Tam geri almada işaretli hata (7,7,5) → (0,0,0). Bu dönüş 123 kod². V3’te (7,6,3) → (7,5,4) yalnız 2 kod². Fazladan 121 kod² hatanın tamamı hızlı dönüşle açıklanıyor.
* Dokulu 30’da yarı geri almanın en kötü 5 × 5 penceresi base ağda (73,112), 4 numaralı karede +181 kod². Alt ağda (106,101), 6 numaralı karede +158 kod². İkisi de ikinci yaşta. Tam geri almada aynı ağlarda en kötü pencereler 6 numaralı karede sırasıyla (106,101) ve (105,101).
* Base ışıkta tam geri almanın en kötü 5 × 5 penceresi (107,157) merkezinde 7 numaralı karede +945 kod². Aynı karede Beech’e göre en büyük pencere artışı (156,185) merkezinde +1.174 kod². Kare ve koordinatlar sıfırdan, yaş birden başlar.

## Kapsam ve tekrar

[Ölçüm kaydı](evidence/stillpair.json) yerel Mesa 25.2.8, llvmpipe LLVM 20.1.2, 256 bit ile 384 × 216 çözünürlükte üretildi. İki ağ × dört koşul × iki eş × 12 kare × üç yol = **576 yeni yazılımsal Vulkan karesi**. Yollar V3 ile iki geçici Beech kopyası. Önceki Beech ve Maple görüntüleri ile geçerlilik işaretleri SHA-256 doğrulamasıyla okundu. Adaylara V3 görüntüsü verilmedi. V3 tekrarındaki 7.497.648 kanal ve 24 ölçüm satırı öncekiyle eşleşti. V3, Beech ve Maple'ın toplam 72 başvuru satırı Glade CI kaydıyla aynı. Yeni tanılar yerel ölçümlerdir. Çalışan SPIR-V'de üç Beech yolunda da 173 görüntü okuma, 47 yazma ve 18 bariyer var. Fiziksel GPU, süre ve oyun sahnesi bu deneye dahil edilmedi.

Beech’e göre bütün olaysız eşlerde ve geçerli geçmiş, sıfır boşluk ve pozitif g_new ortak koşulu dışındaki olay merkezlerinde toplam sıfır kanal değişti. Bu ortak koşul ek hareket ve merkez denetimlerini kapsamadığından gerçek etkinlik için üst sınır verir. İlk yaşta geçmiş tümüyle geçersizdi. İlk yaş bu nedenle Beech'le özdeş kaldı.

Kayıtta `scores` yaş toplamlarını, `transitions` önceki ve güncel geçmişin geçerliliğine göre dört durumu tutuyor. `01` geçersizden geçerliye, `11` iki uçta da geçerli. `contrasts` her iki yöntem arasındaki artışları ve azalışları ayrı tutar. `worst` mutlak izi ve `worst_step` geçiş kare hatasını karşılaştırır. `spots` bu tepe konumlarının altı yaştaki işaretli RGB farklarıdır. [Doğrulama](test_stillpair.py) depodaki kayıtlarla bağımsız çalışır.

Tam tekrar için [önceki ölçümdeki](GLADESURFACE.md) Mesa ortamını, dondurulmuş V3 dizini `v3` ile eski ham kayıt klasörü `result` değişkenlerini kullanın. Bu klasörde `record.json`, iki ağın `.bin` dosyaları ve üretilmiş kaynaklar bulunmalı. [Katsayı tanısının](evidence/energycurve.json) kayıtlı kontrol özetleri de doğrulanır. Önceki testlerin tekrar çalıştırılması gerekmez. Odak dizininden çalıştırın.

```bash
taskset -c 3 python3 -B test_stillpair.py
export TMPDIR=/workspace/scratch/stillpair
mkdir -p "$TMPDIR"
log=$(mktemp)
taskset -c 3 python3 -B stillpair.py --capture "$v3" "$result" | tee "$log"
new=$(head -1 "$log")
taskset -c 3 python3 -B stillpair.py --collect "$new" "$result"
taskset -c 3 python3 -B test_stillpair.py
```
