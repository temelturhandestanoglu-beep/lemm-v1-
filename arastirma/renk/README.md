# Renk sadakati, HUD koruması, bantlaşma (Lemmylevni 2.1)

Sorun: eski oyunlarda NR açılınca siyah seviyesi, ton eğrisi ve renkler oyunun kendi görüntüsünden kayıyor.

## Dosyalar

- `koruma_ref.py`: `OptiScaler/dlssnr/amd/GoruntuKoruma.h` gölgelendiricisinin işlemci karşılığı.
- `koruma_test.py <renk.png>`: gerçek bir karede yapay NR kaymasıyla sınama.
- `warp_karsilastir.py <exe> <klasör>`: GPU kodunu (WARP) işlemci karşılığıyla karşılaştırır; CI'da çalışır.
- `olcum.py <klasör>`: oyundan gelen NR öncesi/sonrası çiftlerini (`giris/nr/cikis-NNN.png`) ölçer: siyah seviyesi,
  ton farkı, doygunluk, ton kayması, kaba ΔE, ayrıntı, bantlaşma, HUD, titreşim, hale.
- `seviye-esleme/`: 2.1.16 renk adayı (bilateral ızgara ile seviye eşleme). Simülasyon, sonuçlar ve yayımlamama kararı
  ([README](seviye-esleme/README.md)). 2.1.16 ve 2.1.17'deki tek ortak kayma kuralının kaydı da burada.
- `ton-esleme/`: menüdeki **Ton ve renk eşleme**nin şimdiki yöntemi. Referans, ölçüler, sınavlar ([SINAV](ton-esleme/SINAV.md)) ve ürünle
  karşılaştırma (`warp.py`).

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

## 2.1.1 deneysel

- Yeni ayarlar 8 bit SDR, ölçeklemesiz NR ile sınırlıdır ve varsayılan kapalıdır.
- HUD hareket eşiği yarım kod seviyesidir. Maskeyi değişen pikselde aynı karede temizler. Açma, kapama, boyut değişikliği ve sahne kesimi geçmişi geçersiz kılar.
- Zamansal filtre değişmemiş 5×5 komşulukta, dithering öncesi FP16 geçmişin farkını ±4/255 ile sınırlayıp %85 uygular. İki ek RGBA16F tampon 2560×1440 için toplam 56,25 MiB tutar. HUD geçmişi ayrıca gerekir.
- Gölge düzeltmesi düşük kontrastta en fazla 2/255 uygulanır. Yerel aralık 0,035 ile 0,08 arasındayken giderek azalır. Hale düzeltmesi yalnız yüksek kontrastta 5×5 giriş aralığının 3/255 dışına taşan parlaklığa en fazla 0,5/255 müdahale eder.
- 8×8 seçimi grup boyutunu ve enterpolasyon ölçeğini birlikte değiştirir. Varsayılan 16×16 kalır. WARP süresi, derleme ve disk erişimi hariç komut gönderimi, kopyalar ve beklemeyi kapsar. Fiziksel ekran kartının FPS değeri değildir.

### Pozlama ve siyah seviyesi incelemesi

PresentExperimental.h ölçeklemesiz yolda Frame nesnesine oyun pozlama dokusu bağlamaz. LmxxfBackend.cpp GameExposure bu durumda 0 döndürür.
MochizukiNrRuntime.cpp yalnız pozlama pozitifken beyaz değerini pozlamaya böler. MochizukiRenoKeys.inc varsayılan Codec 2 (Auto), SDR black restore 0 (Auto) ve Neural floor guard açık değerlerini verir.
MochizukiNrRuntime.cpp Auto değerini 3, Off değerini 0 olarak dönüştürür. nr_renodx.cpp içindeki SDR geri yükleme koşulu codec_mode ve sdr_black_restore değerlerinin ikisinin de sıfırdan farklı olmasını ister.
SDR (legacy codec) günlük metni tek başına Classic seçildiğini göstermez. Yeni kod pozlamayı, codec seçimini ve model girişini değiştirmez.

### Doğrulama

WARP testinde çift boyutlu blok karşılaştırması, tek seviyelik değişim, maske bırakma, 5×5 alan sınırı, sahne sıfırlama, karanlık dokuda ayrıntı koruma ve hale sınırı denetlenir.
Yapay bozulmalara karşı işlemci testleri gerçek oyun ve fiziksel GPU kabulünün yerini tutmaz.
