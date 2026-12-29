### İlk 30 dakikalık değişken WARP koşusunda özel bellek

GitHub Actions `52610298122` (`6b622409`) varsayılanları. Bunlar önceki bağımsız süreçler. Yeni ortak ayar koşusuna veya sonraki aday sürüme taşınmadı. Üç iş ZIP’inin SHA-256 değerleri ve READY–PASS satırları doğrulandı. İlk 120 saniye ile son kısa A örneği ayrı tutuldu. A 1920×1080, B 2560×1440. Ölçüm `PrivateUsage`.

| Süreç | Oturmuş A/B örnekleri | A/B net değişim KiB | A/B Theil–Sen MiB/dk | Son çeyrekte A/B değişim KiB |
|---|---:|---:|---:|---:|
| Kodsuz | 112/113 | −12/−12 | 0/0 | 0/0 |
| Özgün 2.1.22 | 108/109 | +868/+880 | +0,00363/+0,00752 | +328/+320 |
| İlk K2 | 107/108 | +1.308/+1.272 | +0,04350/+0,04236 | −8/−4 |

**K2 şüpheli, özgün 2.1.22 belirsiz.** K2’nin son çeyrek eğimleri sıfır. Yine de son iki çeyreğin medyanları 14/4 KiB yükseldi. İlk ve son çeyrek farkları 942/940 KiB olup kodsuz dağılımın 56 KiB aralığını aşıyor. Önceki karar eşiği korundu. Beşinci dakikadan itibaren 2.1.22’de 443, K2’de 449 tanıtıcı ve her ikisinde 9 iş parçacığı sabit.

`acilis217.cpp` içindeki istemci, üç RGBA8 tamponunu boyut değişiminden önce kuyruğu boşaltıp bırakıyor. Çıplak üç tamponun B−A farkı hizalama hariç 18.900 KiB. Aynı çevrimde B−A medyanı kodsuz 18.968, özgün 55.132, K2 55.136 KiB ve üçünün fark eğimi sıfır. Bu, çözünürlükle değişen tekrarlı maliyetle uyumlu. Kodsuz süreçte aynı çözünürlükteki yükseliş görülmedi. Her iki boyutta zamanla görülen artışın nedeni belirlenemedi. Son kısa A ölçümü sırasıyla 16, 1.500, 1.141 ms sonra alındı. Kodsuz süreçte bile önceki B’den yalnız 36 KiB düşük. Oturmuş A veya kapanış sonrası kalan tahsis gibi kullanılamaz.

Sabit boyutlu havuz olasılığı var. Tahsis sahibi, serbest bırakma, canlı D3D nesnesi ve kapanış sonrası örnek yok. Bu veriler havuz sınırını, kaçağı veya ürün içindeki sorumlu kodu doğrulamıyor. Bir sonraki ayırıcı ölçümde aynı eşiklerle süreç sayacı yanında tahsis/serbest bırakma ve son A’da tam bekleme ile kapanış sonrası sayaçlar gerekli.
