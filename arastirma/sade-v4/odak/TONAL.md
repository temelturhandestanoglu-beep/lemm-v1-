# Sade 3,00 · Renk ve ışık tepkisi

## Dondurma öncesi karar

[Merkez](JOINT.md) serisinde Relief’in düz koyu duvardaki ortalama izi 0,09646’dan 0,05341’e, dalgalanması 0,07458’den 0,06142’ye indi. İki dalgalanma koşulu, renkli duvar, pek çok renk adımı ve iki NVIDIA görüntü uzaklığı geriledi. Relief, 96 eğitim bölgesinde Q’dan hesaplanan ek değişim için 1,94 tasarım hedefinin de altında kaldı. Önceki ham merkez sinyalini kullanınca yüzey karşı deneyinde yeni RGB adımları 2.159’dan 16’ya indi. İkinci açık karede iz 1,0388’den 1,5342’ye çıktı. Duruşta da gerçek renk önemli.

Bu seride dört aday da Relief’in aynı geçici yenilemesini kullanır. Değişen tek hesap, geçici düzeltmeden önceki renk cevabıdır. Böylece yeni renk tepkisinin önceki hareket kazanımına ne yaptığını bağımsız ölçebiliriz. Hazır görüntü karıştırılmıyor, komşuların RGB renkleri kullanılmıyor. V3 yalnız ölçüm kontrolü.

## Kısıt ve alt sınır

Y = Q + Fw. F, ölçülmüş giriş X ve P, Q geçişlerinden hesaplanan kanal başına değerleri ve aynı pikseldeki üç kanalın ortalamasını içerir. S = Q − X, T = (Q − P) − (P − X). [Yön, genlik ve bağıl renk terimleri](tonaltrain.py) 32 sütun yapar. X = P = Q ise her terim sıfırdır. 96 eğitim bölgesindeki aynı girişlerden hesaplanan ikinci momentler önceki serinin ortak sütunlarıyla eşleştirildi.

Yalnız bu doğrusal uzayda ve son sınırdan önce, N3, N1, X ve Q hedeflerini F’nin sütunlarına dik izdüşümle ayırabiliyoruz. Her hedef için sabit dik bileşenin kare normu hem maliyetten hem ilgili eşik karesinden düşülüyor. Kalan problem [üç kürenin aynı anda kısıtladığı en yakın nokta](FRONTIER.md). [İzdüşüm betiği](tonalbound.py) özgün uzayın ikil alt sınırını bağımsız hesaplayıp erişilen hata karesiyle 10⁻⁸ kod² içinde doğrular.

| Eğitimdeki doğrusal uzay | N1 ≤ 7,46 ve X ≥ 14,03 ve Q ≥ 1,94 | Ek güven payı ile N1 ≤ 7,39 ve X ≥ 14,08 ve Q ≥ 2,04 |
|---|---:|---:|
| Önceki sekiz terim | 3,908562 | 4,093961 |
| 32 terim | 3,795131 | 3,991798 |
| Yalnız toplam artışa dayalı alt uzay | 3,889570 | 4,281062 |

Bunlar N3 RMS alt sınırları. V3’ün aynı eğitimdeki N3 hatası 3,885202. Güven payı yalnız ayrı bir duyarlılık deneyi. İki arama stil koşullarında çözüm bulamadı. Bu tek başına olanaksızlık kanıtı değil. [Bütün aramalar](evidence/tonalstudy.json) kayıtlı. Önceki üç tasarım eşiği ile ürünün tam geçiş ölçütleri değişmedi.

## Gerçek çıkış

Katsayılar 1/8192’nin katlarına yuvarlanıyor. 96 eğitim bölgesinin tamamında hem ham hem son çıkış ölçülüyor. Bir kısıt ihlalinde yalnız o kısıtın iç payı artırılıyor. Her girişim kaydediliyor. [Doğrudan çözüm](evidence/tonalfit.json) ve [sabit düşük ışık ya da düşük değişim cevabı](evidence/tonalanchor.json) ayrı.

| Aday | Yöntem | Eğitim N3 | N1 | X’ten RMS | Q’dan RMS |
|---|---|---:|---:|---:|---:|
| Timbre | Genişletilmiş 32 terim | 3,817489 | 7,446710 | 14,031876 | 1,940494 |
| Ochre | 26 terim | 3,834832 | 7,439073 | 14,032252 | 1,941510 |
| Vellum | Koyu merkezde Relief’in sabit cevabı, kalan ışıkta serbest düzeltme | 3,907783 | 7,448254 | 14,031126 | 1,940774 |
| Agate | Küçük S için Relief’in ilk türevini koruyan düzeltme | 3,845255 | 7,448377 | 14,033254 | 1,943084 |

Sadece ilk 96 bölge kullanıldı. Stil adı, konum, başka bölgeden katsayı veya V3 çıktısı giriş değil. Eğitim hataları başarı sayılmaz. Dört adayın kodu ve ağırlıkları ayrılmış bölgelerin, yeni hareket sınavının ve iki Vulkan kaydının sonuçları okunmadan sabitlendi.
