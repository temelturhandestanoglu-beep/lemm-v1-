# 18. seri · Renk yönü ve FP16 çevrimi

**Ön tanı. Denenen haliyle yeni yöntem reddedildi.** Mica’nın en büyük duyarlılık sorunu, X ve Q sabitken P’nin bir kod oynamasıydı. Renk yönünü X ve Q’dan sabit tutunca V3’ün sabit olduğu P karşılaşmalarındaki yeni sıçramalar iki fazda da sıfıra indi. Q da oynadığında sorun sürüyor. Ayrıca tam güvende zorunlu Q etki sınırı sağlanmadı. Burada hiçbir yeni shader adayı veya fiziksel GPU sonucu yok.

## İki ayrı işlem

Y, yarı güvenli Mica çıktısı, Q ikinci görüntü. D, özgün X, P, Q ile hesaplanan Helium merkez artışı. D’nin kanal farkları X ve Q sabitken P’den bağımsız. D’ye üç kanalda aynı olan ortalama(Y−Q−D) eklenir. [Ortak kaydırma](PROJECTION.md) bu isteği **değişmeyen** yasal RGB aralıklarına yerleştirir. Çözüm, mümkünse talep edilen üç kanal farkını korur. Bu tanıda eksik katkıdan yalnız ortak parlaklık isteği alınıyor. Kaybolan renk etkisinin ölçümü bu nedenle zorunlu.

İkinci işlem FP16 saklamanın etkisini ayırır. Sekiz bit ölçeğinde z için en yakın tam sayı k, tam ortada yukarı yuvarlama ile seçilir. z önce [k−7/16, k+7/16], ardından özgün RGB düzeltme aralığına kırpılır. Müdahale en çok 1/16 kod. 0–1 arasındaki sonlu bir sayının en yakın FP16’ya çevrilmesinde azami hata 255/4096 koddur. Son sınır ilk kırpmayı bozmadığında, 255/4096 < 1/16 olduğundan RGB8 sonucu k olur. Gözlem hattındaki asıl yuvarlama değiştirilmedi.

İki kanal aynı t kadar hareket ediyorsa, floor(a+t+½)−floor(b+t+½) yalnızca floor(a−b) veya ceil(a−b) olabilir. Böylece doğrudan bu kuralla kodlanan sabit yönün renk adımı en fazla birdir. Gerçek hatta son aralık, FP16 ve eşitlikte çifte yuvarlama devrede. İlk faz P denemesinde iki işlemin birlikte kullanıldığı değişmiş girdilerin 4.017 kanalında amaçlanan k alınamadı. Sıfır yeni olay bütün görüntüler için kanıt sayılmaz.

## Tek kod sınavı

[Betik](quantguard.py) 14. serinin [sabit girdilerini](NULLPROBE.md) ve 17. serinin Mica kontrolünü kullanır. Her hücre faz 0 / faz 1. Tam 196.608 karşılaşmanın V3 renk farkı değişmeyen alt kümesinde, FP16 ve RGB8 ardından adayın R−G veya B−G değerinin bir koddan çok değiştiği olay sayısıdır. Güven %50. İçerik gerçek oyundaki sıklığı temsil etmez.

| Değişim | V3 sabit | Mica | Yalnız FP16 payı | Yalnız yön | İkisi |
|---|---:|---:|---:|---:|---:|
| P | 162.196 | 52.860 / 47.990 | 52.813 / 47.842 | 0 / 0 | 0 / 0 |
| Q | 2.424 | 526 / 605 | 509 / 556 | 381 / 438 | 376 / 431 |
| P ve Q ters | 2.695 | 950 / 807 | 936 / 768 | 373 / 476 | 367 / 453 |

Ayrıca V3 maskesi olmadan P’de yalnız yön ile 2 / 0, ikisi birlikte 0 / 0 olay var. Q’da Mica 13.389 / 96.202 iken ikisi birlikte 38.570 / 41.684. İlk fazdaki artış önemli. V3 maskesini iyileştirmek tüm noktaları iyileştirmedi. [Tam kayıt](evidence/quantguard.json) koyu ve kalan merkezleri de ayırır.

## Etkiyi koruma denetimi

[İkinci hesap](quantenergy.py) yalnız 96 eğitim bölgesini okur. Her stilde Mica kontrolü [önceki ölçüm](SUPPORTENERGY.md) ile karşılaştırılır. X ve Q uzaklıklarının alt sınırları 14,03 ve 1,94. N1 üst sınırı 7,46. Bu koşullar tam güvendeki merkez içindir. Alt satırlarda eksiltilmiş çiftle hesaplanan çıktının özgün X ve Q’ya uzaklığı ayrıca gösterilir.

| Girdi ve yöntem | X | Q | N1 | N3 | N3 renk | N3 ayrıntı |
|---|---:|---:|---:|---:|---:|---:|
| Tam · Mica | 14,03150 | 1,94050 | 7,44932 | 3,87537 | 2,65947 | 2,70910 |
| Tam · yalnız FP16 payı | 14,03151 | 1,94052 | 7,44933 | 3,87537 | 2,65950 | 2,70911 |
| Tam · yalnız yön | 14,03223 | 1,93267 | 7,45078 | 3,87375 | 2,64816 | 2,71200 |
| Tam · ikisi | 14,03224 | 1,93268 | 7,45078 | 3,87375 | 2,64820 | 2,71202 |
| B eksik, A güncel · Mica | 15,02296 | 3,71658 | 8,11441 | 5,02891 | 3,56304 | 3,35055 |
| B eksik, A güncel · ikisi | 14,19956 | 3,03639 | 7,38580 | 4,96395 | 3,20151 | 3,32443 |
| A eksik, B güncel · Mica | 13,35330 | 3,36414 | 7,84203 | 4,74448 | 4,27103 | 3,60504 |
| A eksik, B güncel · ikisi | 13,04749 | 3,06287 | 7,46290 | 4,76654 | 4,09665 | 3,53800 |

Eksik çiftte güncel bileşen bütünüyle korunur. Yalnız karşı bileşen yarı güvenle ve 0,6 dolgu kuralıyla üretilir. İkinci fazda N3 hatası artıyor. [Stil ve durum ayrımı](evidence/quantenergy.json) korunuyor. Bir sonraki merkezde etki koşullarını sınırlama ve kodlama sonrasında da çözüme dahil etmek gerekiyor.
