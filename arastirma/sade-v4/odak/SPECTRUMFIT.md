# 16. seri · Işık kontrastı ve etkinin sınırları

Yalnız 96 eğitim bölgesinde üç stil için aynı katsayılar arandı. Her kanalın karanlık ve aydınlık uçtaki kontrastı sırasıyla s/(X+Q+6/255) ve s/(2−X−Q+6/255). s = Q−X. Her kontrastı s, |s| ve s’nin kanal ortalamasıyla çarpmak altı yeni vektör verir. Doğrudan RGB ve üç kanala ortak katkı ayrı öğrenilir. Parlaklık alt uzayının son 12 boyutu yalnız ortak artış verir. [Taban](spectrumbasis.py) · [çözüm](spectrumfit.py) · [kayıt](evidence/spectrumfit.json).

[Önceden seçilen](SPECTRUM-PLAN.md) üç stil sınırlarının tümü hem 1/8192 adımlı katsayılarla ham sonuçta hem de RGB sınırından sonra zorunlu. Her adımda açık veren koşullar en az açık kadar ve ayrıca 0,002 kod sıkılaştırılır. Nihai değerlendirme ölçütü değişmez. Tablo sınırlama sonrası birleşik RMS değerlerini verir. X ve Q için yüksek, N1 ve N3 için düşük değer iyi.

| Boyut | N1 hedefi | Adım | N1 | X | Q | N3 | Karar |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 32 | 7,46 | 5 | 7,44642 | 14,04468 | 1,94131 | 3,99112 | Prizm ve Iris |
| 32 | 7,34 | 1 | — | — | — | — | Uygun çözüm yok |
| 44 | 7,46 | 3 | 7,45529 | 14,05903 | 1,94826 | 3,91982 | Eğitim karşılaştırması |
| 44 | 7,34 | 9 | 7,29418 | 14,03237 | 2,03086 | 4,34593 | Amber ve Topaz |

44 bileşende daha sıkı N1 koşulu, N3 hatasını 0,42611 kod artırıyor. İki boyuta ait seçilen temel modeller ayrıca N1 hedefi bakımından da farklıdır. Sonuç farkı yalnızca P’nin etkisine bağlanamaz. Önceki görüntülerle genelleme ve hareket sonuçları bu tabloya dahil değil.

## 32 bileşende daha sıkı hedef neden olmadı?

SLSQP tekil matrisle durdu. Sayısal çıktısı güvenilir bir alt sınır olarak kullanılamaz. Ayrı bir [kesin kesir testi](test_spectrumfit.py) ondalık kayıtlardaki matrisler ve hedefler için bunu denetler. Her stilde N1 üst sınırı için hatanın karesinden sınırın karesini, X ve Q alt sınırları için sınırın karesinden hatanın karesini çıkar. Uygunluk için bu dokuz farkın tamamı sıfır veya negatif olmalı. Sırayla (56, 27, 0, 253, 152, 0, 358, 153, 0) / 1000 ile çarpılıp toplandıklarında sabit terimden 0,34 çıkarılsa bile matris pozitif tanımlı. Böylece bu tabanda ham çıkış şartı herhangi bir gerçek katsayı dizisi için imkânsız. Sınır sonrası hesabı veya başka mimarileri kapsamaz.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B spectrumfit.py "$DATA"
python3 -B spectrumfit.py
python3 -B -m unittest test_spectrumfit
~~~
