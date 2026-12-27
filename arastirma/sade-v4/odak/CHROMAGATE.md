# 20. seri ön eleme · Giriş rengini taşımanın bedeli

[19. serinin sabit merkezinde](GROVE-PLAN.md) bir kodluk Q değişimi büyüyebiliyor. Bu kez giriş renk bilgisini yalnız net değişim ölçüsünde ekledik. Amaç aynı N1, X ve Q bütçelerinde N3’ü düşürürken Q ile taşınan kanal farklarını korumaktı. Kapsam 3,00 için üç stildeki 96 eğitim bölgesi, 1.119.744 örnek. Bağımsız sınav, hareket veya Vulkan puanı üretilmedi.

## Kurulum

s = Q−X, C(v) = v−ort(v). Y = Q + g·(1,1,1) + β C(s) + w C(X) h(s). g için [16 terim](SPARSEGREY.md) yeniden eğitildi. X = P = Q özdeşliği korunuyor. β için sıfır ve serbest iki durum, iki N1 bütçesi ve altı h ile 24 çözüm arandı. h için k ∈ {2,8,16} ile iki seçenek var.

- Enerji oranı ‖s‖² / (‖s‖² + (k/255)²).
- Tepe oranı min(1, ‖s‖∞ 255/k).

Her grupta ham N3’ü en küçük uygulanabilir yönü seçip 1/8192 katsayı adımı ve [yedi aşama](LOCKFIT.md) için aynı iç sıkılaştırmayı uyguladık. Dört grupta da enerji seçildi. Aşağıdaki X, Q, N1, N3 değerleri yasal RGB aralığına taşınmış sürekli çıktıdan. Son sütun X ve P sabitken Q’nun yeşil kodunu merkeze doğru bir adım değiştirince ham R−G veya B−G hareketi bir kodu aşan örnek sayısı. Bu işlem renk duyarlılığını ölçer. V3 sabitliği koşulu ve tarihçe yok.

| β | N1 sınırı | k | w | N1 | X | Q | N3 | Aşım |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 7,46 | 16 | −0,057495 | 7,45423 | 14,03335 | 1,94038 | 3,82475 | 1.069.924 |
| 0 | 7,38 | 16 | −0,069214 | 7,37230 | 14,04024 | 1,94183 | 4,00737 | 1.069.924 |
| 0,022705 | 7,46 | 16 | −0,045776 | 7,45361 | 14,03677 | 1,94145 | 3,82826 | 1.119.742 |
| 0,056030 | 7,38 | 8 | −0,034302 | 7,37319 | 14,04602 | 1,94154 | 4,00719 | 1.119.744 |

## Etkiyi ayırma

Eksi ağırlık tek başına renk kaybını kanıtlamaz. Diğer tüm ağırlıkları koruyarak yalnız w terimini kaldırdık. İki durumda da aynı yasal aralık ve saklama yolu kullanıldı. Ölçülen büyüklük ‖(R−G,B−G)‖₂. Bu basit renk farkı algısal doygunluk ölçüsü değildir. “Yakın” ve “Uzak” bu büyüklüğü aynı pikseldeki N3’e göre değerlendiriyor. “Eşleşme kaybı” uzaklaşanların alt kümesi.

| β | Sınır | Sürekli azalma | Yakın | Uzak | Eşleşme kaybı | RGB8 azalma | RGB8 uzak | RGB8 eşleşme kaybı |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 7,46 | 1.077.879 | 516.687 | 561.192 | 213.772 | 446.727 | 140.854 | 28.184 |
| 0 | 7,38 | 1.077.868 | 511.859 | 566.009 | 213.771 | 473.171 | 162.267 | 32.818 |
| 0,022705 | 7,46 | 1.077.741 | 582.031 | 495.710 | 18.330 | 396.310 | 113.938 | 18.169 |
| 0,056030 | 7,38 | 1.077.044 | 571.414 | 505.630 | 18.330 | 456.373 | 156.249 | 24.092 |

β = 0 ve 7,38 için ortalama 18,08596’dan 17,13064’e düşüyor. N3’teki ortalama 16,96132. Ortalama yakınlaşırken önceden doğru olan 213.771 örnek kayboldu. Rengi bu kadar yaygın azaltan dört yön de burada elendi. İleri deney için renge dik bir yönün ulaşabileceği hata sınırı ayrı incelenecek.

[Çözüm kayıtları](evidence/chromagate.json) · [Piksel karşılaştırmaları](evidence/chromaloss.json). Dosya denetimleri için bu dizinde `python3 -B chromagate.py` ve `python3 -B chromaloss.py`. Yeniden hesaplamak için her ikisine sırayla dokuz JPEG dizinini argüman verin. Tek iş parçacıklı BLAS kullanın.
