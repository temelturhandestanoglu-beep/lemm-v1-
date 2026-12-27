# Bir faz eksikken sabit çıkışı kestirmek · 3,00

**İlk katkı biliniyorsa sekiz katsayılı kestirim iki kez aynı katkıyı kullanmaktan üç stilde de daha düşük hata verdi.** İkinci katkı biliniyorsa sonuç stile bağlı. İki stilden öğrenip üçüncüsünde denediğimizde Standard’da sekiz katsayı, Natural ve Cinematic’te tekrar daha iyi. Her iki gözlemde de tüm bu karşılaştırmaların ortalaması ortak ışık teriminden düşük.

## Deneyin sınırı

Tek sahnenin yalnız 96 eğitim bölgesinde, her stilde (2i+j) mod 4 = 0 koşulundaki 32 bölgenin 108 × 108 iç pikselini kullandık. 288 değerlendirme bölgesi, hareket dizileri ve N1/N3 panelleri kullanılmadı. Hedef T, `ffeb2d8` sürümündeki [Helium veya Horizon](nullmodel.py) yönteminin gerçek X, P, Q ile geçmişsiz, tam güvenli ve sınırlama sonrası çıkışı. Bu ölçü aynı yöntemin sabit çıkışını açıklamayı sınar. Gerçek bir ışık değişimindeki ilk kare, NVIDIA hedef hatası veya oyun performansı ölçülmedi.

Gözlenen f, slot 0 için P−X ve slot 1 için Q−P. Kestirimler yalnız X ve f alıyor. Eksik katkı 0,6f varsayılarak Q₀ = kırp(X + 1,6f) oluşturuldu. Bu, `joined` içindeki yerel güven ve geniş alan desteğinin sıfır olduğu, önceki paya dönülmediği ve sonradan stil dönüşümü yapılmadığı özel durumu temsil ediyor. Gerçek Q’yu vermek X, Q ve f’den eksik katkıyı birebir çıkarma olanağı verirdi.

Tüm yöntemlerin ortak çıkışı Y = Q₀ + limit(Q₀, d). [Mevcut sınırlayıcı](echomodel.py) kanal başına 14 kod ve kullanılabilir renk aralığını gözetiyor.

- **Işık** için d, [mevcut ortak ışık terimi](bandmodel.py).
- **Tekrar** için P′ = kırp(X + f), Q′ = kırp(X + 2f). Aynı tam modelin bu iki girişle ürettiği Y′ kullanılarak d = Y′−Q₀ alındı. Kayıttaki `repeat_raw` ikinci sınırlamadan önceki Y′ değerini ayrıca ölçüyor.
- **Doğrusal** kestirim f ve kanallarının aritmetik ortalaması için iki katsayı kullanıyor.
- **Sekiz** katsayılı kestirim dört vektöre ve kanal ortalamalarına birer katsayı uyguluyor. Vektörler f, |f|, f × m/(m+32/255) ve f × e/(e+36/255²). Burada m, X’in kanal ortalaması ve e = f·f. Girdiler 0 ile 1 ölçeğinde, f işaretli. f = 0 iken her iki kestirim de sıfır ekliyor.
- **Sınır** için d = T−Q₀. Hedefin kendisine erişilen bu hesap, ortak sınırlayıcıyla ulaşılabilen en yakın kayan noktalı çıkışı gösteriyor. Çalışma sırasında kullanılmaz.

Her aday ve slot için ayrı en küçük kareler çözümü kullanıldı. Öğrenilen artışın hedefi limit(Q₀, T−Q₀). Katsayılar 1/8192’ye yuvarlandı. `weights.all` 96 bölgeden, stil anahtarlı katsayılar diğer iki stilin 64 bölgesinden hesaplandı. Çapraz ölçüm yalnız yeni kestirime ait. Sabit hedef modeli üç stilin 96 bölgesinde daha önce öğrenilmişti ve aynı sahne konumları stiller arasında ortak.

## Sonuçlar

Kanal başına ortalama mutlak hata, FP16’ya çevrilip en yakın RGB8 koduna yuvarlanmış Y ve T arasında hesaplandı. “Dışarıda” sütunları iki stilden öğrenip üçüncü stile uygulanan üç turun birleşimi. Diğer öğrenilmiş sütunlar eğitim hatası.

| Bilinen | Hedef | Işık | Tekrar | Doğrusal | Sekiz | Dışarıda doğrusal | Dışarıda sekiz | Sınır |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| P−X | Helium | 3,4813 | 2,8863 | 2,5744 | 2,3914 | 2,6061 | 2,4654 | 0,1668 |
| P−X | Horizon | 3,3632 | 2,6915 | 2,4407 | 2,2846 | 2,4691 | 2,3563 | 0,1615 |
| Q−P | Helium | 3,4818 | 3,2017 | 3,2376 | 3,1551 | 3,2691 | 3,2073 | 0,5900 |
| Q−P | Horizon | 3,6529 | 3,3848 | 3,4009 | 3,3105 | 3,4296 | 3,3619 | 0,6074 |

İki stilden öğrenilen sekiz katsayı, ortak ışığa göre P−X bilinirken iki hedefte de 87 bölgede iyileşme ve 9 bölgede kayıp verdi. Q−P bilinirken iki hedefte de 84 bölge iyileşti ve 12 bölge geriledi. Örneğin Q−P ile Helium’da Standard hatası tekrardaki 3,5427’den 3,3526’ya inerken Natural hatası 2,9507’den 3,0906’ya çıktı. Hedefi doğrudan kullanınca bile Q−P durumundaki hata daha büyük. Bu farkın bir kaynağı Q₀’ın konumu ve son sınırlama.

[Kayıt](evidence/gapfit.json) bölge sırasını, katsayıları, normal denklem matrislerini, kayan noktalı MAE ve RMSE’yi, R−G ile B−G hatalarının ortak RMS’ini ve RGB8 karşılaştırmasını içerir. [NumPy betiğindeki](gapfit.py) `step(x,f,weights)` yalnız sınırlama öncesindeki artışı döndürür. [Birim testleri](test_gapfit.py) gözlenen bilginin ayrımını, eski ışık hesabını, tekrar hedefini, sınırlama uçlarını, katsayı çözümünü ve bir stilin eğitimden çıkarılmasını denetler.

Odak dizininde `DATA` özgün JPEG dizini olmak üzere son komut yalnız kaydı doğrular.

```sh
OPENBLAS_NUM_THREADS=1 python3 -B test_gapfit.py
OPENBLAS_NUM_THREADS=1 python3 -B gapfit.py "$DATA"
OPENBLAS_NUM_THREADS=1 python3 -B gapfit.py
```
