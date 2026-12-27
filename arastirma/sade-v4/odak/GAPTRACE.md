# Işık geçişindeki eksik katkının izlenmesi · 3,00

**Helium’un ilk kare kaybının başlıca kaynağı, geçmiş ölçülemediğinde kullanılan ışık hesabı.** Üçüncü karede kalan izin kaynağı ise geçmiş düzeltmesi. Aynı denemede bunları ayrı ayrı sınadık. Aşağıdaki geçici hesapların hiçbiri 15. seriye kabul edilmiş bir sonuç değildir.

## Gözlem

[Yerel betik](gaptrace.py) kilitli [ışık deneyindeki](../isik/after.cpp) dokuz koşulu iki vekil ağla çalıştırır. Her koşulda 12 karelik olay ve kontrol vardır. Dört görüntü yolu ve bir bayrak ölçümü 2.160 yazılımsal Vulkan karesi tutuyor. Ana CI toplamına eklenmedi. Geçici kopyada yalnız görüntüye giden çıktı değişir. Her denemede ağa giren görüntüler, yeniden başlama, sürüm ve oyun rengi denetlenir. [Ham toplamlar](evidence/gaptrace.json) geçici programların kaynak özetlerini de içeriyor.

Bayrak ölçümünde üç kanal şu koşulları bildirir. Işık ağırlığı tam bir, ağırlık tam sıfır, önceki katkı geçerli. Her kanal yalnız sıfır veya 255 verebilir. Aynı kayıt kararlı kontrol için de alınır. Ağırlık sıfır olsa bile geçmiş geçersiz olabilir. Çevredeki destek eksik geçişin doldurulmasına yetebilir.

- İlk karede 18 × 77.044 = 1.386.792 konumun hiçbirinde geçerli geçmiş yok. 1.232.704 konumda ışık ağırlığı tam bir. Bu, koyu yüzeyde iki aydınlanma deneyi hariç 16 koşulun tüm piksellerini kapsıyor.
- İki aydınlanma koşulunda toplam 72.164 sıfır ve 81.924 ara ağırlık var. Her ikisinde de geçmiş geçersiz.
- İkinci kareden altıncı kareye kadar bütün gözlemlerde ağırlık sıfır, geçmiş geçerli. Durağan eşte altı kare de böyle.

## Hatanın kaynağını ayırma

Sütunlarda 18 durumun ortalama mutlak hatası var. İlk üç kare ayrı gösteriliyor. Son ortalamada altı kare de dahil. Karşılaştırma her yöntemin kendi olaysız eşiyle yapılır. Yerel Helium tekrarı ile [CI ölçümü](evidence/nulllight.json) arasındaki 108 kare ortalamasının en büyük mutlak farkı 0,00001298 koddu. Bit düzeyinde eşitlik yok. V3 satırı CI’dan, diğer satırlar yerel ölçümden geliyor.

| Hesap | İlk | İkinci | Üçüncü | Altı kare | V3’ten kötü / 18 |
|---|---:|---:|---:|---:|---:|
| V3 | 3,45956 | 0,64539 | 0,06683 | 0,71453 | 0 |
| Helium | 4,69154 | 0,50705 | 0,23350 | 0,91368 | 10 |
| Yalnız ışık karışımı kapalı | 3,11177 | 0,50705 | 0,23350 | 0,65038 | 7 |
| Yalnız geçmiş düzeltmesi kapalı | 4,69154 | 0,50700 | 0,03420 | 0,88045 | 10 |
| Ölçülen katkıyı iki kez kullan | 1,35981 | 0,50705 | 0,23350 | 0,35839 | 2 |

Son satırda f güncel, işlenmiş tek katkı. P′ = kırp(X + f) ve Q′ = kırp(P′ + f) alınıyor. Tam güvenli Helium’un sınırlama öncesi merkezi bu çiftten tekrar hesaplanıyor. Işık teriminin yerine Q′−Q ve bu merkez artışının toplamı geçiyor. Asıl Q çevresindeki sınır korunuyor. [Eğitim deneyi](GAPFIT.md) ise önce Y′ üzerinde bir sınır uygular, sonra tahmini Q₀ üzerine ikinci sınır uygular. Bu iki deneyin çıkışı aynı kabul edilemez.

İki ışık müdahalesinde ikinci kareden itibaren olaylı çıkışın Helium’a göre mutlak kanal farkı toplamı sıfır. Geçmiş düzeltmesini kapatmak ilk kareyi hiç değiştirmedi, ikinci ve üçüncü karelerde mutlak farkların toplamı sırasıyla 364 ve 829.179 kod. Bütün müdahalelerde olaysız eş birebir aynı kaldı.

İki kez f ile en büyük orta ton kaybı altı karede 2,55166’dan 0,95699’a indi. Aynı tanıda ikinci ağda koyu duvar kararması 0,28249 ile V3’ün 0,09221 değerinin üzerinde. İki karelik parlama da 0,60345 ile 0,34018’in üzerinde. Bu işlem statik hesabı tekrar çalıştırıyor. Donanım maliyeti ve öteki sahneler hakkında buradan sonuç çıkarılamaz.

## Tekrar

[Derleme ortamı](NULL-REPLAY.md) ile Odak dizininde ilk komut kaydı denetler. İkinci komut Vulkan ile yeniden ölçer ve kaydı yeniler. `flags` dizileri her yaşta olay ve kontrol için üçer sayı, diğerleri olay ile eş hatasının mutlak toplamı, olaydaki Helium farkı toplamı, kontroldeki Helium farkı toplamı ve en yüksek mutlak kanal hatası içerir. İlk üç toplam 3 × 77.044 sayısına bölünür.

~~~sh
python3 -B gaptrace.py
LP_NUM_THREADS=2 python3 -B gaptrace.py --rerun "$V3DIR"
~~~
