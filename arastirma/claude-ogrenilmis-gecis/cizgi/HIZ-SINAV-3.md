# Sade hız sürümü, üçüncü sınav (sınır yazımı)

24 Aralık 2026, yeni sahneler puanlanmadan önce yazıldı.

## İkinci sınavın sonucu: h23 kaldı

2560x1440 gerçek görüntülerin sekizi de geçti. Yeni beş Cronos sahnesinden (640x384, gerçek ağ) ikisi sınırı aştı:

| Sahne | 2 basamaktan çok | 4 basamaktan çok | Sınır |
|---|---:|---:|---:|
| c-koridor, 2,00 | %1,09 | %0,231 | %0,60 / %0,20 |
| c-koridor, 3,00 | %1,95 | %0,643 | %0,60 / %0,20 |
| c-doku, 3,00 | %0,81 | %0,187 | %0,60 / %0,20 |

Fark dağılmış tek piksellerde, çizgi ya da blok yok. Neden: genişliği 1440'tan küçük resimde blok 8 piksel ve blok başına en çok 4 parlaklık değeri vardı; yoğun kontrastta aralık 85 basamağa çıkıyordu. İki halkanın blok ortasından okunması da payın büyük bölümüydü.

Büyük resimde (16 piksellik blok, 8 değer) aynı sahne türü geçiyor: 1728x972'de gerçek ağla %0,11 / %0,021 (2,00) ve %0,08 / %0,022 (3,00).

## Düzeltme: h29

Yalnız küçük resim yolu değişti: blok başına 14 değer, değerin rengi bloğun o parlaklıktaki kendi piksellerinden, halkalar pikselin kendi yerinden. Büyük resimde h23 ile bit bit aynı (1728x972, 2,00 ve 3,00, ağın girdisi dahil), bu yüzden ikinci sınavın 2560x1440 bölümü geçerli. Blok boyu boru hattına sabit olarak veriliyor.

c-koridor ve c-doku artık görülmüş sahneler; h29 ile sırasıyla %0,54 / %0,100 (2,00), %0,41 / %0,065 (3,00) ve %0,02 / %0,001. Bunlar sınav sayılmaz.

## Sınanan sürüm

h29, `il.comp` sha256 `3538b6c7eed21a4c…`, akşamki pakete (`ea986d71`, y1) karşı.

## Yeni, görülmemiş sahneler

Gerçek ağ kaydı, 640x384, 2,00 ve 3,00; sekizinci sınavın sahne üreticisinden, hız çalışmasında hiç kullanılmadı:

- HDR yolu, 12 kare: i-orman, i-doku, i-siren, i-kapi, i-mesale
- Eski oyun yolu, 8 bit, derinliksiz, 10 kare: o-kosu, o-duz

## Sınırlar

`HIZ-SINAV-2.md` ile aynı: ağa giren resim bit bit; ortalama en çok 0,40; 2 basamaktan çok ayrılan en çok %0,60; 4 basamaktan çok en çok %0,20; kanal kayması en çok 0,10. Üç zorunlu ölçü ve görülmüş sahneler (on Cronos sahnesi, gp, hp) yeniden koşulur.

Bir kez puanlanır. Bir sınır tutmazsa sonuç "geçti" diye yazılmaz.
