# Crossroom · Renk sınırına yakınlığı öğrenme

**Altı eğitim denemesinden üçü yedi aşamada 105 denetimi de geçti.** En küçük paylar dar. Bu modellerin tamamı 3,00 için CPU deneyi. Kodu gölgelendiriciye taşıma, ayrılmış NVIDIA görüntüleri, hareket sınavı, bağımsız oyun ve gerçek donanım onayı kapsam dışı. V3 kullanımda.

[Model](crossroom.py) · [Testler](test_crossroom.py) · [Altı denemenin bütün turları](evidence/crossroom.json) · [Önceki sekiz deneme](CROSSLEAF.md)

## Değişiklik

[Önceki adım ölçümü](CROSSSTEP.md), sınırlamanın ve saklamanın ham cevabı büyütebildiğini gösterdi. X ve P sabitken bir Q kanalı bir kod arttığında [Crossleaf](CROSSLEAF.md) ham üst sınırını koruyoruz. X ve P’den hesaplanan parlaklık işlevi, her birinin en dar kanalında 0 veya 255’e kalan mesafeyi de kullanıyor. d bu mesafeyse r = d/(d+6). Bu değer girdi yerini veya sahne etiketini içermez.

40 eski özelliğe 29 yeni parlaklık terimi eklendi. Bunlar r ile P−X değişiminin işaretli ve mutlak çarpımları, P’ye göre karanlık ağırlığı ve üç kanal arasındaki ilişkilerdir. Ortalaması çıkarılan bir üçlünün üçüncü sütunu ilk ikisinin negatif toplamı olduğu için çıkarıldı. [Pigment’ten](PIGMENT.md) Base tek renk eğrisi, X giriş koduna göre ağırlıklandırılmış iki eğri, SplitX her kanal için iki ayrı eğri kullanır. Hepsinde Q düzeltmesi aynı merkezdeki diğer iki kanala altı ayrı yoldan aktarılır. b = Q − P, t = Q − 2P + X.

İlk turda doğrusal özellikleri eğitip 1/8192 adımına yuvarladık. Katsayı toplamı kısıtlarını koruduk. Sonraki turlarda her ölçünün en kötü saklama farkını ham hedefe ekledik. Ardından her katsayının ±1 ızgara adımında en büyük karesel ihlali ne kadar değiştirdiğini doğrudan hesapladık. Kısıtlara uyan en iyi düşüşü seçip en fazla 48 defa tekrarladık. İlk başarılı turda veya altıncı turdan sonra durduk. Bunlar çözüm arama sınırlarıdır. Kabul eşiklerinin tamamı korundu.

## Eğitim sonuçları

Üç stilde toplam 96 eğitim bölgesi. Son turdaki FP16 → RGB8 sonuçları, RMS kod. İhlal sütunu son turun **yedi aşamasının tamamında** en büyük karesel farkı verir. Sıfır altı tüm eğitim şartlarının geçtiğini gösterir. Katsayı sayısı kullanılan sıfırdan farklı değerdir.

| Model | Tur | Katsayı | N1 | X | Q | N3 | İhlal, kod² | Kalan / 105 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base/b | 6 | 82 | 7,44022 | 14,02970 | 1,95183 | 3,88644 | +0,010199 | 19 |
| Base/t | 6 | 81 | 7,43757 | 14,02952 | 1,95098 | 3,88718 | +0,016197 | 23 |
| X/b | 4 | 85 | 7,44016 | 14,03001 | 1,95448 | 3,88496 | −0,000241 | 0 |
| X/t | 6 | 84 | 7,43749 | 14,02967 | 1,95286 | 3,88642 | +0,010184 | 23 |
| SplitX/b | 2 | 105 | 7,44189 | 14,03110 | 1,95807 | 3,88358 | −0,011279 | 0 |
| SplitX/t | 2 | 102 | 7,44108 | 14,03222 | 1,95745 | 3,88355 | −0,004218 | 0 |

X/b’nin saklanan birleşik X değeri alt sınırın yaklaşık 0,000009 kod üzerinde. SplitX/b’nin en dar karesel payı korumalı saklamadaki Natural N3 değerinden, SplitX/t’nin payı ham birleşik N1’den geliyor. Çıktı formatı veya hesap sırası değiştiğinde bu payların korunacağı varsayılamaz. Katsayı sayıları yüksek. Bu biçimleri gerçek FPS avantajı olarak yorumlamıyoruz.

## Tekrar

Odak dizininde `python3 -B test_crossroom.py` ve `python3 -B crossroom.py` ile yapıyı ve her eğitimin hesap zincirini doğrulayın. Özgün dokuz görüntüyle yeniden üretim için [Glade ortamında](GLADE-REPLAY.md) aşağıdaki adımlar kullanıldı.

~~~sh
out=$(mktemp -d)
for mode in base x splitx; do
  python3 -B crossroom.py "$DATA" "$mode" "$out/$mode.json"
done
python3 -B crossroom.py --join "$out"
~~~
