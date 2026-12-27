# 96 bölgede en büyük kayıpların dağılımı

[Plan](REGIONTAIL-PLAN.md) · [Kod](regiontail.py) · [Denetim](test_regiontail.py) · [Her bölge ve katsayı](evidence/regiontail.json)

**İki eksende ağırlık 1, eğitimdeki en kötü 24 sonucun ortalama kaybını 0,33043'ten 0,24939'a düşürdü. 105 eğitim kontrolünün tümünü geçti.** Buna rağmen N3 hedefinde V3'ten kötü 62 bölge var. Bu katsayıların daha önce ayrılmış 288 bölge veya hareket dizilerinde başarılı olduğuna ilişkin ölçüm yok.

Yalnız 3,00 faz 0. Üç stilde 32'şer bölgenin tam merkezindeki 108 × 108 piksel. Kayıp, adayın bölge MSE değerinden sabit V3 bölge MSE değeri çıkarılıp V3 bölge MSE artı bir kod kareye bölünerek hesaplandı. Ölçek birimsiz. Referans için önceki sürekli V3 kıyası korundu. İyileşmede fark negatif. İki NVIDIA hedefine ait 192 değerin en büyük 24'ü her çözümde yeniden seçildi.

Çözümde eşik z de bir değişken. Sıralı ortalamanın eşdeğeri z + toplam(maks(0,kayıp−z))/24 ifadesinin en küçük değeri. Sıralı dizinin 24. ve 25. değerleri arasında bu fonksiyonun eğimi sıfır, daha büyük eşiklerde pozitif, daha küçüklerde negatif veya eşitlikte sıfır. Çözüm sırasında pozitif parça (u + √(u²+10⁻⁸))/2 ile yaklaştırıldı. Bildirilen sonuçlar tam sıralamayla çıkarıldı. Çözücü tek bir yerel çözüm döndürür. Eğitimdeki etki alt sınırları yüzünden küresel en iyilik iddiası yok.

## FP16 üzerinden RGB8

N1 ve N3 sütunları aynı 96 bölgedeki RMS. Kayıp sayıları o hedefte V3'ün üstünde kalan bölgeler. Son sütun, Q zaten N3'e eşitken R−G ve B−G fark vektörünün normunun azaldığı piksel sayısı. Birleşik eğitim koşullarında yer almayan bu ölçü de kayıp olarak saklandı.

| Renk | Ağırlık | Geçemeyen / 105 | En kötü 24 | En kötü tek | N1 | N3 | N1 kayıp | N3 kayıp | Norm kaybı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| single | 0 | 0 | 0,33344 | 1,32185 | 7,44820 | 3,87637 | 27 | 65 | 17077 |
| single | 0,25 | 0 | 0,30997 | 1,21311 | 7,44680 | 3,87753 | 29 | 66 | 17903 |
| single | 1 | 18 | 0,22038 | 0,78529 | 7,44614 | 3,88612 | 30 | 64 | 19727 |
| single | 4 | 33 | 0,14392 | 0,40092 | 7,45692 | 3,88625 | 39 | 62 | 20792 |
| fork | 0 | 0 | 0,33043 | 0,97280 | 7,44202 | 3,87012 | 23 | 65 | 25123 |
| fork | 0,25 | 0 | 0,31498 | 0,92111 | 7,44154 | 3,87075 | 22 | 64 | 25173 |
| fork | 1 | 0 | 0,24939 | 0,69920 | 7,43900 | 3,87725 | 27 | 62 | 23272 |
| fork | 4 | 36 | 0,14885 | 0,35297 | 7,44855 | 3,89337 | 31 | 64 | 17775 |

Tüm son çözümlerde en kötü göreli artış Natural stilinde 56 numaralı eğitim bölgesinde, N3 için gerçekleşti. Bu aynı fiziksel konumda hareketin etkisi üç stilde farklı. İki eksende ağırlık 0'dan 1'e çıkınca aynı konumdaki N3 hatası Natural'da 3,231'den 2,975'e indi. V3 değeri 2,190. Standard'da 4,149'dan 4,204'e, Cinematic'te 3,398'den 3,431'e çıktı. Tek bir ağır bölgeyi düzeltmenin karşılığında aynı materyalin diğer görünüşlerinde kayıp oluşabiliyor. Bölgeye, stile veya konuma bağlı özel bir dal eklenmedi.

Ağırlık 4 ile iki eksen daha düşük yerel hata verdi. Buna karşılık 36 eğitim koşulu bozuldu. Dört adayın puanlarına bu deneyin hiçbir sonucu aktarılmadı.
