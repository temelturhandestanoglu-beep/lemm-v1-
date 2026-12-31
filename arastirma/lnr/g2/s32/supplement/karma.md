# G32'de iki eğitim alanını karıştırma

[Geliştirme ön kaydı](../docs/karma-on-kayit.md) · [Sonuçlar ve kimlikler](../evidence/karma.json.gz)

Özgün G32, ray2'de eğitilen S32'den başlar. Light32 denetimi de bu geçmişi taşır. Burada yeniden eğitim sırasında her dört yamadan ikisini eski ray2 eğitim kümesinden çekmenin etkisini sınadık. Yeni alan 16 dizi ve 8 geometri, eski alan 16 dizi ve 4 geometri içerir. Karma kolda alan başına 400 adımda 800, 1.200 adımda 2.400 yama kullanıldı. Eşit olan yama sayısıdır. Sahne çeşitliliği, piksel ölçeği ve belirsiz pikseller sonrası geçerli örnek sayısı değişebilir.

Her iki koşu özgün G32 eğitim kodu ile 400'de durdu. Model, Adam ve rassal sayı durumlarından 1.200'e sürdü. İki denetim adımı sırasıyla 6d1486568826 ve ac8d5e6f2ba8, karma adımlar 4f3b2bc22e40 ve ddb4958a7a1a SHA-256 öneklerine sahiptir. İlk denetim özgün G32 ile bayt düzeyinde eşleşti. Tam özetler, örnek sırası özeti ve eğriler sayısal kayıtta. Kontrol noktaları ve yeni ağırlıklar özel çalışma dizininde kaldı.

G2 dizininden aynı ortamı kullanarak yeniden üretmek için aşağıda LIGHT32 ve RAY2 değişkenlerini train ve dev alt dizinlerini içeren özel veri köklerine ayarlayın. Sonuç dizini yeni olmalı.

```sh
export PYTHONPATH=s32:. PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 s32/rehearsal32.py "$LIGHT32" "$RAY2" .work/karma
python3 s32/rehearsal_eval32.py "$LIGHT32" "$RAY2" .work/karma .work/karma.json.gz
```

## Geliştirme sonuçları

Eski ray2'de eyer ve çadır aileleri ikişer diziyle, Light32'de sekiz aile birer diziyle temsil edildi. Doğrusal FP32 ve sRGB8 giriş ile çıkışın yeniden doğrusal uzaya çevrildiği benzetim aynı T ile ölçüldü. Doku, iz, ters iz, yüzey yaşı 2→3 sıçraması ve ek kanal kırpma oranı sütunları FP32'dir. Her sayı aile ortalamasıdır.

|Alan|Model|MAE FP32|MAE sRGB8|Doku|İz 1|Ters 1|Sıçrama|Ek kırpma|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|ray2|X|0,062358|0,062382|0,016343|0,000000|0,000000|0,029616|0,000000|
|ray2|S32|0,039732|0,039760|0,016159|0,012909|0,005892|0,022310|0,003412|
|ray2|G32 (400)|0,061240|0,061370|0,016401|0,001251|0,000587|0,029688|0,000111|
|ray2|G32 (1200)|0,060437|0,060502|0,016822|0,004976|0,001385|0,029430|0,000359|
|ray2|Karma (400)|0,053052|0,053058|0,016354|0,003377|0,004183|0,028983|0,000420|
|ray2|Karma (1200)|0,051107|0,051148|0,016639|0,005317|0,005506|0,028763|0,001305|
|light32|X|0,021191|0,021264|0,012566|0,000000|0,000000|0,016704|0,000000|
|light32|S32|0,055456|0,055483|0,017835|0,006703|0,001190|0,040545|0,000480|
|light32|G32 (400)|0,020934|0,021027|0,012570|0,000406|0,000345|0,016686|0,000000|
|light32|G32 (1200)|0,021127|0,021207|0,012612|0,000880|0,000610|0,016779|0,000000|
|light32|Karma (400)|0,024108|0,024214|0,012824|0,001780|0,000547|0,018526|0,000044|
|light32|Karma (1200)|0,026070|0,026125|0,013140|0,002266|0,000900|0,019878|0,000062|

## Eşli farklar

Kazanç karşılaştırılan denetimden yeni koşulun MAE'sini çıkarır. Aralıklar yalnız sekiz bağımsız ailesi olan Light32'de verildi. Son sütun Light32'nin en kötü aile farkıdır.

|Koşul|Ölçüm|ray2 kazancı|Light32 kazancı|%95 alt|%95 üst|En kötü|
|---|---|---:|---:|---:|---:|---:|
|Karma etkisi 400|fp32|0,008188|-0,003173|-0,004773|-0,001984|-0,008187|
|Karma etkisi 400|srgb8|0,008312|-0,003187|-0,004804|-0,001996|-0,008255|
|Karma etkisi 1200|fp32|0,009330|-0,004943|-0,008567|-0,002394|-0,016495|
|Karma etkisi 1200|srgb8|0,009355|-0,004919|-0,008538|-0,002389|-0,016428|
|Süre etkisi G32|fp32|0,000803|-0,000193|-0,000569|0,000127|-0,001358|
|Süre etkisi G32|srgb8|0,000867|-0,000179|-0,000565|0,000137|-0,001344|
|Süre etkisi karma|fp32|0,001945|-0,001963|-0,004015|-0,000659|-0,008721|
|Süre etkisi karma|srgb8|0,001910|-0,001911|-0,003942|-0,000617|-0,008629|

**KALDI.** Eski ray2 hatasının bir bölümü geri kazanılıyor. En düşük karma hatası bile eski S32'den 0,011374 yüksek. İki eski aileyle genelleme gösterilemez. Eşit 1.200 adımda çadırın siyah hatası +0,007473 ve eyerin ilk ters izi +0,005285 kötüleşiyor. Yeni Light32 alanında hem 400 hem 1.200 adımda X'in gerisine düşülüyor. En ağır MAE kaybı iki bütçede de araba ailesinde. Aile içi malzeme gerilemesi 400'de arabanın ten grubunda +0,021224, 1.200'de avizenin kumaş grubunda +0,032978. 0,001 koruma sınırının açıkça üzerindeler. Yalnız yeni alanda adım sayısını üçe çıkarmak da yeni alanı iyileştirmedi. Eşit sekiz ailedeki ortalama MAE değişim aralığı sıfırı içeriyor.

İki veri kaynağı aynı tek kareli model için farklı ışık hedefleri, örnek yoğunlukları ve malzeme dağılımları tanımlar. Karışımın bir alanı iyileştirirken diğerini bozması tek başına nedenin istatistiksel dağılım farkı, hedef uyuşmazlığı veya model kapasitesi olduğunu ayırt etmez. Eski başarıyı koruduğu ya da oyun için uygun olduğu sonucuna varılamaz.

## Ek koruma deneyi

İlk altı Light32 nötr denetiminde en büyük mutlak çıkış farkı G32 için 7,45×10⁻⁹ ve 1.200 adımlık karma için 5,96×10⁻⁸. Eski geliştirmede en düşük MAE'yi veren karma koşulu sonradan tanı amacıyla özgün G32 ile karşılaştırdık. Bu karşılaştırma ön kayıt dışında kaldı. [Ek ölçümler](../evidence/karma-p1.json.gz) için aynı ortamda `python3 s32/rehearsal_p1.py "$LIGHT32" "$RAY2" .work/karma .work/karma-p1.json.gz` çalışır. Etki, arayüz dışı |Y−X| ortalamasıdır. Her dizi eşit ağırlıklı, her alanda aile başına dizi sayısı eşittir.

|Koşul|Kodlama|Etki ray2|Etki Light32|P1 konum|P1 genişlik|P1 geçiş|Kırpılan kanal|
|---|---|---:|---:|---:|---:|---:|---:|
|G32|FP32|0,002353|0,001752|0,03785|0,07091|0,06816|0|
|Karma 1200|FP32|0,019863|0,010175|0,30538|0,58441|0,77580|1512|
|G32|sRGB8|0,002086|0,001547|0,05730|0,09258|0,16747|0|
|Karma 1200|sRGB8|0,019823|0,010093|0,33488|0,65074|0,79254|2544|

P1 sütunları 10.080 profil satırında piksel cinsinden en büyük hatadır. İki modelde kayıp geçiş sayısı sıfır. G32'nin sRGB8 geçiş hatası da 0,1'i aşıyor. Karma modelde her iki kodlamada konum ve genişlik sınırı aşıldı. Gri 0,1→0,8 basamağında kırpma öncesi tepe artık G32'de 1,36×10⁻⁸ ve karma modelde 1,90×10⁻⁸ kalırken renkli P1 profillerinde FP32 pozitif ve negatif hale tepeleri +0,00908 ve −0,00228'den +0,06215 ve −0,04230'a gitti. Gri kimliği korunurken renkli profiller bozulabiliyor. Bu denemeden aday çıkmadı.
