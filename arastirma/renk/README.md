# Renk sadakati, HUD koruması, bantlaşma (Lemmylevni 2.1)

Sorun: eski oyunlarda NR açılınca siyah seviyesi, ton eğrisi ve renkler oyunun kendi görüntüsünden kayıyor.

## Dosyalar

- `koruma_ref.py`: `OptiScaler/dlssnr/amd/GoruntuKoruma.h` gölgelendiricisinin işlemci karşılığı.
- `koruma_test.py <renk.png>`: gerçek bir karede yapay NR kaymasıyla sınama.
- `warp_karsilastir.py <exe> <klasör>`: GPU kodunu (WARP) işlemci karşılığıyla karşılaştırır; CI'da çalışır.
- `olcum.py <klasör>`: oyundan gelen NR öncesi/sonrası çiftlerini (`giris/nr/cikis-NNN.png`) ölçer: siyah seviyesi,
  ton farkı, doygunluk, ton kayması, kaba ΔE, ayrıntı, bantlaşma, HUD, titreşim, hale.

## Yöntem

- OKLab'da 16x16 blok ortalamaları; NR'nin kaba L (ton/siyah) ve a,b (renk) farkı oyunun karesine geri çekilir.
  Blok farkı piksele oyunun L'sine göre kenar duyarlı büyütülür (sigma 0.1). İnce ayrıntı NR'den kalır.
- HUD: kamera hareket ederken (blokların %30'undan fazlası değişirken) değişmeyen ve kenar üstündeki pikseller; maske
  8 karede dolar, piksel değişince yarıya iner, 1 piksel genişletilir.
- Dither: 8 bit (ya da 10 bit) yuvarlamadan önce ±0.5 adım iç içe gradyan gürültüsü.

## Sonuçlar (oyunda değil)

- World at War karesi (1280x720'ye küçültülmüş), yapay NR kayması (siyah +, doygunluk x1.25, sıcak kayma, ayrıntı x1.8):
  kaba ΔE 0.0469 -> 0.0008, doygunluk 1.83x -> 1.04x, NR ayrıntısının %99.7'si kaldı.
- Siyah: koruma sonrası en karanlık %1, "oyunun tonu + NR ayrıntısı" beklentisine yakın (4.0 / beklenen 2.5 / oyun 5.3,
  0-255). NR'nin ayrıntısı en koyu pikselleri biraz daha koyu yapar; bu NR'nin kendisi, korumanın ezmesi değil.
- WARP (CI): işlemci karşılığından fark en fazla 0.125/255; HUD yazısında oyunun karesinden fark 0.074/255, HUD dışında
  NR'den fark 0.125/255; dither aralığı [-0.623, 0.500]/255.
- Bilinen sınır: düz, kenarsız HUD alanları (tek renk kutu içi) HUD sayılmaz; NR orada kalır. Kayan sahnede kenar boyunca
  hiç değişmeyen uzun düz kenarlar (kusursuz yatay çizgi, yatay dönüş) HUD sanılabilir.
