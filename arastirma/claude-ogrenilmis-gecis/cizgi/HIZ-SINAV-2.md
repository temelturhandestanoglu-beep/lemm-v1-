# Sade hız sürümü, ikinci sınav (sınır yazımı)

24 Aralık 2026, yeni sahneler puanlanmadan önce yazıldı.

## İlk sınavın sonucu: h18 kaldı

`HIZ-SINAV.md` ile sınanan h18 (h14'ün daha az bellek trafikli hâli) ilk iki bölümü ve üç zorunlu ölçüyü geçti, üçüncü bölümde kaldı: gemi (cas) resminde blok sınırındaki fark sıçraması blok içinin 1,17 katı, sınır 1,15.

Neden: açılan duvarın değerleri 16x16 (küçük resimde 8x8) piksellik blok başına bir kez hesaplanıyor, piksel yalnız kendi bloğunun değerini okuyordu; bir blok bitip öteki başlarken değer sıçrıyordu. Koşan figürün düz duvarda açtığı yerde ölçüldü (640x360, yapay ağ): blok kenarında ortalama 0,29 basamak, en büyüğü 9,5 basamak. Akşamki pakette (y1) aynı yerlerde 0,047 ve 4,0. Ortalama fark sınırları bunu göstermiyordu.

Düzeltme (h22): piksel, çevresindeki dört bloktan okur; her değer dayandığı yer kadar ve rengi piksele yakın olduğu kadar sayılır. Aynı ölçü: 0,044 ve 1,2 basamak. h23 = h22 + bu karenin resmi kopyalanmadan sonraki kareye kalır (görüntü bit bit aynı).

## Sınanan sürüm

h23, `il.comp` sha256 `3531e8c6e01ed99d…`, akşamki pakete (`ea986d71`, y1) karşı. Ağ cevapları kayıttan ya da (2560x1440'ta) uydurma ve görüntüye bağlı; yazılım sürücüsü. Ekran kartı ölçümü değildir.

## Yeni, görülmemiş sahneler

1. 2560x1440 gerçek görüntüler, kaba vektörlü: `blur.png`, `fsr-ray-regeneration-sample.png`, `lens-sample.jpg`, `fsr3-sample.jpg`. Her biri 2,00 derinliksiz ve 3,00 derinlikli.
2. Cronos yolu, gerçek ağ kaydı: c-duz, c-doku, c-acik, c-koridor, c-fener (640x384, 12 kare; 2,00 ve 3,00).

Görülmüş sahneler (on Cronos sahnesi, gp, hp, ilk dört gerçek görüntü, üç zorunlu ölçü) aynı sınırlarla yeniden koşulur.

## Sınırlar (her sahnede, y1'e göre)

| Ölçü | Sınır |
|---|---|
| Ağa giren resim | bit bit aynı |
| Ortalama fark | en çok 0,40 basamak (255'te) |
| 2 basamaktan çok ayrılan piksel | en çok %0,60 |
| 4 basamaktan çok ayrılan piksel | en çok %0,20 |
| Kanal ortalamasının kayması | en çok 0,10 basamak |
| Blok sınırında fark sıçraması / blok içi (2560x1440) | en çok 1,15 |
| 16 piksel boyunca tutarlı sıçramanın binde birlik ucu, blok sınırında / blok ortasında (2560x1440, dikey ve yatay ayrı) | en çok 1,50 |
| Kare kare değişim (2560x1440) | y1'in en çok 1,02 katı |

Üç zorunlu Sade ölçüsü: ortalama kenar izi en çok 2,836, açık duvar izi en çok 1,000, kask arkasındaki ton farkı en çok 1,351.

Ürün testinde (düz duvar, koşan figür): blok kenarındaki ortalama sıçrama blok ortasındakinin en çok 1,2 katı, en büyüğü en çok 2 basamak.

Yeni sahneler bir kez puanlanır. Bir sınır tutmazsa sonuç "geçti" diye yazılmaz.
